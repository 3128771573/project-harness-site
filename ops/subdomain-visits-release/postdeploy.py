"""Install only this task's host collector; never exposes a public write endpoint."""
import json,os,pathlib,shutil,subprocess,sys


def main():
    os.umask(0o077)
    stage,backup=map(pathlib.Path,sys.argv[1:]);root=pathlib.Path('/data/harness/subdomain-logs')
    target=pathlib.Path('/app/harness/ops/subdomain-visits');target.mkdir(parents=True,exist_ok=True)
    assert not pathlib.Path('/etc/cron.d/harness-subdomain-visits').exists()
    source=stage/'ops/subdomain-visits/collector.py'
    compile(source.read_text(),str(source),'exec')
    shutil.copy2(source,target/'collector.py');(target/'collector.py').chmod(0o600)
    cron='SHELL=/bin/sh\nPATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin\n* * * * * root /usr/bin/python3 /app/harness/ops/subdomain-visits/collector.py >> /data/harness/subdomain-logs/collector.log 2>&1\n'
    (backup/'collector.cron').write_text(cron)
    path=pathlib.Path('/etc/cron.d/harness-subdomain-visits');path.write_text(cron);path.chmod(0o644)
    subprocess.run(['/usr/bin/python3',str(target/'collector.py')],check=True)
    print('Subdomain collector installed; existing cron jobs and order-sync preserved',flush=True)


if __name__=='__main__':main()
