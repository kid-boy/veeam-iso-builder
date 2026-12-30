from __future__ import annotations
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from veeam_iso_builder import build, state
from veeam_iso_builder.iso import create_data_iso, extract_iso_file, inspect_iso, sha256
from veeam_iso_builder.media import Catalog
from veeam_iso_builder.profiles import ProfileValidationError, build_appliance_files
from veeam_iso_builder.state import save_settings, load_settings

ADMIN='Ab1!Cd2@Ef3#Gh4$'
OFFICER='Xy1!Za2@Bc3#De4$'
TEMPLATE='''<unattendedInstallationConfiguration bundle="Vbr" mode="install" version="1.0"><properties><property name="ACCEPT_EULA" value="0"/><property name="VBR_SQLSERVER_USERNAME" value="dummy"/><property name="VBR_SQLSERVER_ENGINE" value="0"/></properties></unattendedInstallationConfiguration>'''

@unittest.skipUnless(shutil.which('xorriso'), 'xorriso is required for ISO integration tests')
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.old_config=os.environ.get('XDG_CONFIG_HOME'); os.environ['XDG_CONFIG_HOME']=str(self.root/'config')
        self.old_data=os.environ.get('XDG_DATA_HOME'); os.environ['XDG_DATA_HOME']=str(self.root/'data')
    def tearDown(self):
        for key,val in [('XDG_CONFIG_HOME',self.old_config),('XDG_DATA_HOME',self.old_data)]:
            if val is None: os.environ.pop(key,None)
            else: os.environ[key]=val
        self.tmp.cleanup()
    def get(self,image,name):
        with tempfile.TemporaryDirectory(dir=self.root) as d:
            p=Path(d)/'file'; extract_iso_file(image,'/'+name,p); return p.read_text()
    def cfg(self):
        return {'hostname':'test-vbr','veeamadmin_password':ADMIN,'veeamso_password':OFFICER,'accept_licenses':True}
    def test_vsa_and_via_seed_iso(self):
        for kind,filename in [('vsa','veeam-vbr-autoinstall.json'),('via','veeam-proxy-autoinstall.json')]:
            out=self.root/(kind+'.iso'); build.appliance(out,kind,self.cfg())
            self.assertEqual(json.loads(self.get(out,filename)),{'install_mode':'install'})
            user=self.get(out,'user-data')
            self.assertIn('isPasswordCrypted',user); self.assertIn('$6$',user); self.assertNotIn(ADMIN,user); self.assertNotIn(OFFICER,user)
            self.assertIn('timezone: Asia/Seoul',user); self.assertNotIn('ntp:',user)
            self.assertIn('local-hostname: test-vbr',self.get(out,'meta-data'))
            self.assertEqual(out.stat().st_mode & 0o777,0o600)
        history=(self.root/'config/veeam-iso-builder/history.jsonl').read_text()
        self.assertNotIn(ADMIN,history); self.assertNotIn(OFFICER,history)
    def test_static_mac_and_invalid(self):
        files=build_appliance_files(appliance='VSA', static_ip='192.0.2.10/24', first_nic_mac='00:50:56:00:00:01', gateway='192.0.2.1', dns_servers=['192.0.2.53'], **self.cfg())
        self.assertIn('00:50:56:00:00:01',files['network-config']); self.assertIn('192.0.2.10/24',files['network-config'])
        with self.assertRaises(ProfileValidationError): build_appliance_files(appliance='VSA',static_ip='192.0.2.10/24',first_nic_mac='',gateway='192.0.2.1',**self.cfg())
        with self.assertRaises(ProfileValidationError): build_appliance_files(appliance='VSA',hostname='x',veeamadmin_password=ADMIN,veeamso_password=OFFICER,accept_licenses=False)
    def test_windows_answer_structure(self):
        template=self.root/'vbr.xml'; template.write_text(TEMPLATE)
        out=self.root/'windows.iso'; build.windows(out,None,template,None,accept_veeam=True,accept_windows=True,first_logon=True)
        import xml.etree.ElementTree as ET
        root=ET.fromstring(self.get(out,'VbrAnswerFile_install.xml'))
        values={x.attrib['name']:x.attrib['value'] for x in root.find('properties')}
        self.assertEqual(values['VBR_SQLSERVER_ENGINE'],'1'); self.assertEqual(values['VBR_SQLSERVER_INSTALL'],'1')
        self.assertNotIn('VBR_SQLSERVER_USERNAME',values)
        windows_xml = self.get(out,'Autounattend.xml')
        ET.fromstring(windows_xml)
        self.assertIn('FirstLogonCommands', windows_xml)
        self.assertIn('install-vbr.cmd', windows_xml)
        self.assertIn('Veeam.Silent.Install.exe',self.get(out,'install-vbr.cmd'))
    def test_catalog_verify_duplicate_import_export_and_no_source_delete(self):
        a=self.root/'a.iso'; create_data_iso(a,{'hello.txt':'hello'},'TEST')
        b=self.root/'b.iso'; shutil.copy(a,b)
        catalog=Catalog(); scanned=catalog.add_source('directory', str(self.root)); self.assertEqual(len(scanned), 2)
        second=next(x for x in catalog.entries if x['path'] == str(b))
        self.assertEqual(second['duplicate_of'],str(a)); self.assertTrue(catalog.verify(str(a)))
        for suffix in ('json','csv'):
            p=self.root/('catalog.'+suffix); catalog.export(p); self.assertTrue(p.stat().st_size)
            self.assertEqual(len(catalog.import_file(p)),2)
        catalog.remove(str(a)); self.assertTrue(a.exists())
    def test_settings_paths(self):
        save_settings({'downloads':str(self.root/'downloads')})
        self.assertEqual(load_settings()['downloads'],str(self.root/'downloads'))
        self.assertTrue((self.root/'downloads').is_dir())

    def test_ubuntu_boot_entries_and_source_unchanged(self):
        tree=self.root/'tree'; (tree/'.disk').mkdir(parents=True); (tree/'boot').mkdir()
        (tree/'.disk/info').write_text('Ubuntu-Server 24.04 LTS amd64')
        (tree/'boot/bios.img').write_bytes(b'\0'*2048)
        (tree/'boot/efi.img').write_bytes(b'\0'*2048)
        source=self.root/'ubuntu-server.iso'
        subprocess.run(['xorriso','-as','mkisofs','-o',str(source),'-V','UBUNTU_SERVER', '-b','boot/bios.img','-no-emul-boot','-boot-load-size','4','-eltorito-alt-boot','-e','boot/efi.img','-no-emul-boot',str(tree)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        before=inspect_iso(source); self.assertTrue(before['bios']); self.assertTrue(before['uefi'])
        digest=sha256(source); output=self.root/'custom.iso'
        build.ubuntu(source,output,{'hostname':'testbox','username':'tester','password':'Test-password1!','packages':['curl']})
        after=inspect_iso(output); self.assertEqual((before['bios'],before['uefi']),(after['bios'],after['uefi']))
        self.assertEqual(sha256(source),digest)
        cfg=json.loads(self.get(output,'autoinstall.yaml')); self.assertEqual(cfg['identity']['hostname'],'testbox'); self.assertTrue(cfg['identity']['password'].startswith('$6$'))
        self.assertNotIn('Test-password1!',json.dumps(cfg))
    def test_catalog_expected_hash_partial_import_and_csv_formula(self):
        a=self.root/'=cmd.iso'; create_data_iso(a,{'hello.txt':'hello'},'TEST'); catalog=Catalog()
        with self.assertRaises(ValueError): catalog.add(str(a),expected='0'*64)
        self.assertEqual(catalog.entries,[])
        catalog.add(str(a),expected=sha256(a).upper())
        self.assertTrue(catalog.verify(str(a),sha256(a))); self.assertFalse(catalog.verify(str(a),'0'*64))
        with self.assertRaises(ValueError): catalog.verify(str(a),'short')
        out=self.root/'c.csv'; catalog.export(out)
        self.assertIn(",'=cmd.iso,",out.read_text()); self.assertEqual(out.stat().st_mode & 0o777,0o600)
        items=self.root/'items.json'; items.write_text(json.dumps([{'path':str(self.root/'gone.iso')},'text',{'path':5},{'path':str(a)}]))
        self.assertEqual(len(catalog.import_file(items)),1); self.assertEqual(len(catalog.failures),3)
        b=self.root/'b.iso'; shutil.copy(a,b); batch=Catalog(self.root/'batch.json'); save=batch.save; calls=[]
        def fail_once():
            calls.append(1)
            if len(calls)==1: raise OSError('disk full')
            save()
        batch.save=fail_once
        added=batch.add_source('directory',str(self.root))
        self.assertEqual(len(batch.failures),1); self.assertEqual(Catalog(batch.path).entries,added)
    def test_private_state_files(self):
        old=os.umask(0)
        try: save_settings({}); state.record('x','success')
        finally: os.umask(old)
        for name in ('settings.json','history.jsonl'): self.assertEqual((state.config_dir()/name).stat().st_mode & 0o777,0o600)
        self.assertEqual(state.load_history()[0]['event'],'x')
    def test_network_mistakes_are_rejected(self):
        ok={'static_ip':'192.0.2.10/24','first_nic_mac':' 00:50:56:00:00:AB ','gateway':'192.0.2.1'}
        self.assertIn('"00:50:56:00:00:ab"',build_appliance_files(appliance='VSA',**ok,**self.cfg())['network-config'])
        for change in ({'gateway':'198.51.100.1'},{'gateway':'192.0.2.10'},{'static_ip':'192.0.2.255/24'},{'static_ip':''}):
            with self.subTest(change), self.assertRaises(ProfileValidationError): build_appliance_files(appliance='VSA',**{**ok,**change},**self.cfg())
        for extra in ({'via_single_disk':True},{'via_role':'veeam-lhr'},{'timezone':'Asia/Nowhere'},{'ntp_servers':['300.1.1.1']},{'ntp_servers':['a b']}):
            with self.subTest(extra), self.assertRaises(ProfileValidationError): build_appliance_files(appliance='VSA',**extra,**self.cfg())
        user=build_appliance_files(appliance='VSA',ntp_servers=['time.example.com','192.0.2.5'],timezone='Europe/Paris',**self.cfg())['user-data']
        self.assertIn('time.example.com',user); self.assertIn('timezone: Europe/Paris',user)
    def test_ubuntu_ssh_keys(self):
        key='ssh-ed25519 '+'A'*68+' me@example'
        base={'hostname':'h','username':'u','password':'Test-password1!','packages':[]}
        self.assertEqual(json.loads(build.ubuntu_config(**base,ssh_keys=[key]))['ssh'],{'install-server':True,'authorized-keys':[key],'allow-pw':False})
        net={'static_ip':'192.0.2.10/24','mac':'00:50:56:00:00:01','gateway':'192.0.2.1','dns':['2001:db8::53']}
        self.assertEqual(json.loads(build.ubuntu_config(**base,**net))['network']['ethernets']['nic0']['nameservers']['addresses'],['2001:db8::53'])
        self.assertNotIn('ssh',json.loads(build.ubuntu_config(**base,ssh_keys=[''])))
        with self.assertRaises(ValueError) as err: build.ubuntu_config(**base,ssh_keys=['-----BEGIN OPENSSH PRIVATE KEY-----'])
        self.assertNotIn('BEGIN',str(err.exception))
    def test_answer_xml_rejects_doctype_and_size(self):
        for text in ('<!DOCTYPE a [<!ENTITY b "c">]>'+TEMPLATE,TEMPLATE+' '*(4*1024*1024),'<broken'):
            p=self.root/'t.xml'; p.write_text(text)
            for args in ((p,None),(self.root/'good.xml',p)):
                (self.root/'good.xml').write_text(TEMPLATE)
                with self.assertRaises(ProfileValidationError): build.windows(self.root/'w.iso',None,*args,accept_veeam=True,accept_windows=True)
        self.assertFalse((self.root/'w.iso').exists())
    def test_output_does_not_overwrite(self):
        p=self.root/'existing.iso'; p.write_text('keep')
        with self.assertRaises(FileExistsError): create_data_iso(p,{'a':'b'})
        self.assertEqual(p.read_text(),'keep')

if __name__=='__main__': unittest.main()
