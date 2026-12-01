"""Offline guard checks. No SSH, uploads, maintenance or production mutation."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('frontend_release',Path(__file__).with_name('release.py'))
release=importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseGuards(unittest.TestCase):
    def setUp(self):
        temporary_root=Path(__file__).resolve().parents[2]/'.deploy-work'
        temporary_root.mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(prefix='release-guard-',dir=temporary_root)
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.work=self.root/'work';self.work.mkdir()
        frontend=self.root/'frontend';frontend.mkdir()
        (frontend/'src').mkdir();(frontend/'public').mkdir();(frontend/'dist').mkdir()
        (frontend/'package.json').write_text(json.dumps({'version':'1.2.3'}))
        (frontend/'package-lock.json').write_text(json.dumps({'version':'1.2.3','packages':{'':{'version':'1.2.3'}}}))
        (frontend/'index.html').write_text('source')
        (frontend/'.dockerignore').write_text('node_modules\ndist\n')
        (frontend/'src/main.js').write_text('test source')
        (frontend/'dist/index.html').write_text('built')
        for item in frontend.rglob('*'):
            if item.is_file():os.utime(item,(1000,1000))
        os.utime(frontend/'dist/index.html',(2000,2000))
        (self.root/'backend/app').mkdir(parents=True)
        (self.root/'backend/app/main.py').write_text('VERSION = "4.5.6"\n')
        for name,value in [('ROOT',self.root),('WORK',self.work)]:
            guard=patch.object(release,name,value);guard.start();self.addCleanup(guard.stop)

    def test_default_and_prepare_never_deploy(self):
        for arguments in [[],['--prepare']]:
            with self.subTest(arguments=arguments),patch.object(sys,'argv',['release.py',*arguments]),patch.object(release,'prepare',return_value={'release':'test'}) as prepare,patch.object(release,'deploy') as deploy:
                release.main()
                prepare.assert_called_once()
                deploy.assert_not_called()
                self.assertFalse((self.work/'release.lock').exists())

    def test_mismatched_versions_fail_before_network(self):
        (self.root/'frontend/package-lock.json').write_text(json.dumps({'version':'0.0.0','packages':{'':{'version':'0.0.0'}}}))
        with patch.object(release.subprocess,'run') as run,self.assertRaisesRegex(AssertionError,'versions differ'):
            release.prepare()
        run.assert_not_called()

    def test_stale_build_fails_before_network(self):
        os.utime(self.root/'frontend/src/main.js',(3000,3000))
        with patch.object(release.subprocess,'run') as run,self.assertRaisesRegex(AssertionError,'older than'):
            release.prepare()
        run.assert_not_called()

    def test_public_mapping_is_rejected_before_packaging(self):
        ports={
            'harness-frontend':{'80/tcp':[{'HostIp':'0.0.0.0','HostPort':'8080'}]},
            'harness-status':{'80/tcp':[{'HostIp':'127.0.0.1','HostPort':'8082'}]},
            'harness-backend':{'8000/tcp':None},'harness-db':{'5432/tcp':None},
        }
        before={name:{'ports':value,'state':'running'} for name,value in ports.items()}
        before.update(health={'version':'4.5.6'},disk_free_gb=10,access_mode='offline',protected={})
        with patch.object(release.subprocess,'run',return_value=types.SimpleNamespace(stdout=json.dumps(before))) as run,self.assertRaisesRegex(AssertionError,'Unexpected port mapping'):
            release.prepare()
        self.assertEqual(run.call_count,1)
        self.assertEqual(run.call_args.args[0][0],'ssh')
        self.assertEqual(list(self.work.glob('*.tar.gz')),[])

    def state(self,mode='public'):
        return {'access_mode':mode,'protected':{'docker-compose.public.yml':'fixture'},
            'harness-frontend':{'state':'running','ports':{'80/tcp':[{'HostIp':'0.0.0.0','HostPort':'80'}],'8081/tcp':[{'HostIp':'127.0.0.1','HostPort':'8080'}],'443/tcp':[{'HostIp':'0.0.0.0','HostPort':'443'}]}},
            'harness-status':{'state':'running','ports':{'80/tcp':[{'HostIp':'127.0.0.1','HostPort':'8082'}]}},
            'harness-backend':{'state':'running','ports':{'8000/tcp':None}},'harness-db':{'state':'running','ports':{'5432/tcp':None}}}

    def test_known_public_mapping_is_preserved(self):
        self.assertEqual(release.validate_access(self.state()),'public')

    def test_public_mode_rejects_extra_or_exposed_private_ports(self):
        for service,port in [('harness-frontend','9000/tcp'),('harness-backend','8000/tcp'),('harness-db','5432/tcp'),('harness-status','80/tcp')]:
            with self.subTest(service=service):
                state=self.state();state[service]['ports'][port]=[{'HostIp':'0.0.0.0','HostPort':'9000'}]
                with self.assertRaisesRegex(AssertionError,'Unexpected port mapping'):release.validate_access(state)

    def test_mode_cannot_be_inferred_from_permissive_ports(self):
        for mode in ('unknown','offline'):
            with self.subTest(mode=mode),self.assertRaises(AssertionError):release.validate_access(self.state(mode))

    def test_public_overlay_must_be_protected(self):
        state=self.state();state['protected']={}
        with self.assertRaisesRegex(AssertionError,'overlay is not protected'):release.validate_access(state)


if __name__=='__main__':unittest.main()
