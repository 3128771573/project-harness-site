# Python几何海报：用数学生成壁纸

用Python标准库生成潮汐线条与轨道椭圆海报。支持种子、三套配色、自定义标题，输出可无限缩放和继续编辑的SVG。

## 零依赖启动

需要Python 3.9或更新版本，无需pip安装包。Windows可以双击run-windows.bat；macOS/Linux运行sh run-unix.sh。生成的poster.svg可直接用浏览器打开，或导入矢量绘图软件。

## 几个配方

```sh
python poster.py --style tides --palette mint --seed 42 --title "SLOW SIGNALS" --output tides.svg
python poster.py --style orbit --palette violet --seed 7 --title "AFTER HOURS" --output orbit.svg
python poster.py --style tides --palette paper --seed 108 --title "SOFT TERRAIN" --output paper.svg
```

macOS/Linux通常使用python3代替python；Windows也可使用py -3。查看全部参数执行python poster.py --help。

## 原理

潮汐样式由118条曲线组成；每条曲线叠加两组正弦波，并用包络函数让波纹在边缘平缓收束。轨道样式由160个缓慢旋转、平移和扩张的椭圆组成。random.Random(seed)决定初始相位，所以相同参数可复现。

输出是1440×960画布的SVG文本，包含标题、渐变和裁剪区域，不需要绘图库。create_svg可以导入其他Python程序复用；没有依赖命令行状态。

## 保存与修改

默认不覆盖已有文件。换一个输出文件名，或确认要替换时添加--force。标题最多28个字符，自动转义XML特殊字符；中文字体由查看设备提供，跨设备样式可能不同。只有SVG导出；需要PNG时可用自己熟悉的图片工具转换。

## 文件与练习

poster.py为完整源码，sample.svg为实际运行样图。可以在PALETTES中加新配色，改变波纹频率或椭圆角速度。过多路径会增加文件大小与渲染压力，当前数量可作为起点。

全部计算与文件输出发生在本机；不采集数据、不上传图片。

## 使用许可

本项目为本次代码库制作的原创示例，以MIT许可发布，允许复制、学习与修改。完整条款见LICENSE。预览图来自实际程序运行。
