"""Local-only branded order exports. No HTML loading, external fonts or remote image requests."""
import csv
import io
import json
import re
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo
from .orders import STAGES, CARRIERS
from .order_security import utc

KINDS={'physical':'实体订单','custom':'定制订单','service':'服务订单','other':'其他订单'}
EVENTS={'created':'确认登记','edited':'资料调整','progress':'进度更新','status':'阶段调整','note':'内部备注','shipment':'发货',
    'correction':'补充更正','payment':'收退款登记','payment_void':'冲销登记','attachment':'图片留存','link_policy':'链接策略','link_issue':'生成链接','link_revoke':'撤销链接'}
EVENTS.update(receipt='客户确认收货',archive='归档订单',restore='恢复订单')
FONT='HarnessOrderSans'
FONT_PATH=Path(__file__).resolve().parent.parent/'data/fonts/HarnessOrderSans.ttf'

def stamp(value):
    if not value:return '—'
    if isinstance(value,str):value=datetime.fromisoformat(value.replace('Z','+00:00'))
    return utc(value).astimezone(ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d %H:%M:%S')

def money(value):return f'¥ {value/100:,.2f}'

def csv_cell(value):
    value=str(value if value is not None else '')
    return "'"+value if value.lstrip().startswith(('=','+','-','@','\t','\r')) else value

def csv_export(snapshot):
    output=io.StringIO(newline='');writer=csv.writer(output)
    order=snapshot['order'];internal=snapshot['scope']=='internal'
    def row(*values):writer.writerow([csv_cell(v) for v in values])
    row(snapshot['site_name'],'订单记录',order['number'],'北京时间，精确到秒')
    row('导出范围','内部完整记录' if internal else '客户进度记录','导出时间',stamp(snapshot['exported_at']))
    row('订单标题',order['title'],'当前阶段',order['stage_label'])
    row('订单金额',money(order['total_cents']),'登记净收',money(order['net_cents']))
    if internal:row('客户称呼',order['private']['customer_label'],'手机号/后四位',order['private']['phone']);row('内部备注',order['private']['private_note'])
    row('记录类型','业务发生时间','系统录入时间','标题','说明','金额（元）','操作人','修订号')
    for event in reversed(order['events']):
        payload=event['payload']
        row(EVENTS.get(event['kind'],event['kind']),stamp(event['occurred_at']),stamp(event['recorded_at']),payload.get('title',''),payload.get('text',''),
            f"{payload['amount_cents']/100:.2f}" if 'amount_cents' in payload else '',event.get('actor_name','') if internal else '',event['seq'])
    row('收退款方向','发生时间','金额（元）','冲销时间','参考号（仅内部）','说明（仅内部）')
    for payment in order['payments']:
        row('退款' if payment['direction']=='refund' else '收款',stamp(payment['occurred_at']),f"{payment['amount_cents']/100:.2f}",
            stamp(payment.get('voided_at')) if payment.get('voided_at') else '',payment.get('reference','') if internal else '',payment.get('note','') if internal else '')
    return ('\ufeff'+output.getvalue()).encode('utf-8')

def json_export(snapshot):
    return json.dumps(snapshot,ensure_ascii=False,indent=2,default=lambda v:v.isoformat()).encode('utf-8')

def pdf_export(snapshot,images):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image,KeepTogether
    from PIL import Image as PILImage
    if FONT not in pdfmetrics.getRegisteredFontNames():pdfmetrics.registerFont(TTFont(FONT,str(FONT_PATH)))
    cmap=pdfmetrics.getFont(FONT).face.charToGlyph
    def safe(value):
        text=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',str(value or ''))
        return escape(''.join(ch if ch in '\n\t' or ord(ch) in cmap else '□' for ch in text)).replace('\n','<br/>')
    ink=colors.HexColor('#192e36');muted=colors.HexColor('#63757d');accent=colors.HexColor('#227866');line=colors.HexColor('#dce6e3')
    styles={name:ParagraphStyle(name,fontName=FONT,fontSize=size,leading=leading,textColor=color,spaceAfter=after,wordWrap='CJK',splitLongWords=True)
        for name,size,leading,color,after in [('title',24,34,ink,8),('head',13,20,ink,9),('body',10,16,ink,7),('small',8,12,muted,5),('label',9,14,accent,6)]}
    styles['head'].keepWithNext=True
    styles['label'].keepWithNext=True
    def p(text,style='body'):return Paragraph(safe(text),styles[style])
    order=snapshot['order'];internal=snapshot['scope']=='internal';width=A4[0]-88
    stream=io.BytesIO();doc=SimpleDocTemplate(stream,pagesize=A4,leftMargin=44,rightMargin=44,topMargin=90,bottomMargin=58,
        title=snapshot['site_name']+' · 订单 '+order['number'],author=snapshot['site_name'],pageCompression=1)
    story=[p('内部完整记录 · 请妥善保管' if internal else '客户进度记录','label'),p(order['title'],'title'),p('订单号 '+order['number']+'  /  '+order['stage_label'],'head'),
        p(KINDS.get(order['kind'],order['kind'])+' · 登记于 '+stamp(order['created_at']),'small')]
    totals=Table([[p('订单金额','small'),p('登记净收','small'),p('待登记余款','small')],
        [p(money(order['total_cents']),'head'),p(money(order['net_cents']),'head'),p(money(max(0,order['total_cents']-order['net_cents'])),'head')]],colWidths=[width/3]*3)
    totals.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#f0f6f3')),('BOX',(0,0),(-1,-1),.5,line),('LEFTPADDING',(0,0),(-1,-1),12),('TOPPADDING',(0,0),(-1,0),10),('BOTTOMPADDING',(0,-1),(-1,-1),5)]))
    story.extend([Spacer(1,12),totals,Spacer(1,16),p('金额与进度为人工登记，非支付平台到账证明；物流以承运方查询为准。','small')])
    if not snapshot['integrity_valid']:story.append(p('提示：记录完整性检查未通过，请保留此文件并联系管理人核对。','body'))
    if internal:
        private=order['private'];story.extend([Spacer(1,12),p('客户与内部资料','head'),p('称呼：'+private['customer_label']+'    手机号/后四位：'+private['phone']),p('内部备注：'+(private['private_note'] or '无'))])
    story.extend([Spacer(1,16),p('进度与交付时间线','head')])
    for event in reversed(order['events']):
        payload=event['payload'];head=EVENTS.get(event['kind'],event['kind'])+' · '+stamp(event['occurred_at'])
        block=[p(head,'label'),p(payload.get('title',''),'head')]
        if payload.get('text'):block.append(p(payload['text']))
        if payload.get('tracking_number'):block.append(p('承运方：'+payload.get('carrier_label','')+'    运单号：'+payload['tracking_number']))
        if payload.get('corrects_id'):block.append(p('本条为历史记录的补充更正，原记录继续保留。','small'))
        metadata='系统录入：'+stamp(event['recorded_at'])
        if internal:metadata+='    操作人：'+event.get('actor_name','')+'    修订 #'+str(event['seq'])+('    仅后台' if not event['customer_visible'] else '    客户可见')
        block.append(p(metadata,'small'))
        for file_id in payload.get('attachment_ids',[]):
            if file_id in images:
                raw,label=images[file_id]
                with PILImage.open(io.BytesIO(raw)) as img:w,h=img.size
                scale=min((width-20)/w,165/h,1)
                block.extend([Image(io.BytesIO(raw),width=w*scale,height=h*scale,hAlign='LEFT'),p(label,'small')])
        block.append(Spacer(1,8))
        if len(payload.get('text',''))<=500 and len(payload.get('attachment_ids',[]))<=2:story.append(KeepTogether(block))
        else:story.extend(block)
    story.append(KeepTogether([Spacer(1,12),p('收退款登记','head'),p('暂无收退款登记。') if not order['payments'] else Spacer(1,0)]))
    for payment in order['payments']:
        description=('退款' if payment['direction']=='refund' else '收款')+'  '+money(payment['amount_cents'])+'  /  '+stamp(payment['occurred_at'])
        if payment.get('voided_at'):description+='  /  已冲销 '+stamp(payment['voided_at'])
        story.append(p(description))
        if internal:
            story.append(p('说明：'+payment.get('note','')+'    参考号：'+payment.get('reference',''),'small'))
            for file_id in payment.get('attachment_ids',[]):
                if file_id in images:
                    raw,label=images[file_id]
                    with PILImage.open(io.BytesIO(raw)) as img:w,h=img.size
                    scale=min((width-20)/w,165/h,1)
                    story.extend([Image(io.BytesIO(raw),width=w*scale,height=h*scale,hAlign='LEFT'),p(label,'small')])
    story.extend([Spacer(1,22),p('说明：本文件为网站记录快照，后续更正与进展请通过原查询渠道核对。全部时间均为北京时间（UTC+8），精确到秒。','small')])
    def page(canvas,document):
        canvas.saveState();canvas.setFillColor(accent);canvas.roundRect(44,A4[1]-58,25,25,7,fill=1,stroke=0)
        canvas.setFillColor(colors.white);canvas.setFont('Helvetica-Bold',15);canvas.drawString(51,A4[1]-51,'H')
        canvas.setFillColor(ink);canvas.setFont(FONT,11);canvas.drawString(80,A4[1]-47,snapshot['site_name'][:35])
        canvas.setStrokeColor(line);canvas.line(44,A4[1]-71,A4[0]-44,A4[1]-71)
        canvas.setFont(FONT,8);canvas.setFillColor(muted);canvas.drawString(44,34,'订单 '+order['number']+' · '+stamp(snapshot['exported_at']))
        canvas.drawRightString(A4[0]-44,34,'第 '+str(document.page)+' 页 / '+('内部资料' if internal else '客户进度'))
        canvas.restoreState()
    doc.build(story,onFirstPage=page,onLaterPages=page)
    return stream.getvalue()

def receipt_card_export(number,link,site_name,format):
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics import renderSVG,renderPDF
    from reportlab.pdfgen import canvas
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    qr=QrCodeWidget(link,barLevel='M',barBorder=4)
    bounds=qr.getBounds();size=220
    drawing=Drawing(size,size,transform=[size/(bounds[2]-bounds[0]),0,0,size/(bounds[3]-bounds[1]),0,0]);drawing.add(qr)
    if format=='svg':return renderSVG.drawToString(drawing).encode('utf-8')
    if FONT not in pdfmetrics.getRegisteredFontNames():pdfmetrics.registerFont(TTFont(FONT,str(FONT_PATH)))
    output=io.BytesIO();c=canvas.Canvas(output,pagesize=(298,420));c.setTitle(site_name+' · 扫码确认收货')
    c.setFillColor(colors.HexColor('#227866'));c.roundRect(22,365,26,26,6,fill=1,stroke=0);c.setFillColor(colors.white);c.setFont('Helvetica-Bold',16);c.drawString(29,372,'H')
    c.setFont(FONT,12);c.setFillColor(colors.HexColor('#192e36'));c.drawString(58,374,site_name[:16]);c.setFont(FONT,20);c.drawCentredString(149,332,'收货确认')
    c.setFont(FONT,10);c.drawCentredString(149,310,'收到并核对后，请扫码确认收货')
    renderPDF.draw(drawing,c,39,83);c.setFont(FONT,12);c.drawCentredString(149,70,'编号 '+number)
    c.setFillColor(colors.HexColor('#63757d'));c.setFont(FONT,8);c.drawCentredString(149,45,'需核对手机号后四位及图形验证码')
    c.drawCentredString(149,31,'扫码不会自动提交，请核对后主动确认');c.showPage();c.save();return output.getvalue()
