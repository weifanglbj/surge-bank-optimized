"""Regression tests for source mistakes and rule scope. No network or bank requests."""
import copy,importlib.util,json,pathlib,shutil,subprocess,sys,tempfile,unittest
sys.dont_write_bytecode=True
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("bank_build",ROOT/"scripts/build.py")
build=importlib.util.module_from_spec(spec);spec.loader.exec_module(build)
class ReviewTests(unittest.TestCase):
    def setUp(self):self.data=json.loads((ROOT/"domains.json").read_text(encoding="utf-8"))
    def invalid(self,mutate):
        d=copy.deepcopy(self.data);mutate(d)
        with self.assertRaises((ValueError,TypeError)):build.validate(d)
    def test_valid_release(self):build.validate(self.data)
    def test_officially_linked_banking_hosts_are_covered(self):
        for h in ("i.bank.ecitic.com","corp.bank.ecitic.com","wap.bank.ecitic.com","uc.creditcard.ecitic.com",
                  "e.creditcard.ecitic.com","ebanking1.ccb.com.cn","ibsbjstar.ccb.com.cn","s3gw.cmbimg.cn",
                  "wwwcdn.cmbimg.cn","b.pingan.com","b.pingan.com.cn","c.pingan.com","c.pingan.com.cn",
                  "bank-static.pingan.com.cn","bank.pingan.com.cn","creditcard.pingan.com"):
            with self.subTest(host=h):self.assertTrue(build.match(h,self.data["bank"]))
    def test_exact_shared_group_hosts_do_not_expand(self):
        for h in ("sub.b.pingan.com","sub.c.pingan.com.cn","sub.bank-static.pingan.com.cn","pingan.com",
                  "pingan.com.cn","stock.pingan.com","futures.pingan.com","resources.pingan.com"):
            with self.subTest(host=h):self.assertFalse(build.match(h,self.data["bank"]))
    def test_suffix_boundaries_and_case(self):
        self.assertTrue(build.match("API.ICBC.COM.CN.",self.data["bank"]))
        for h in ("icbc.com","api.icbc.com","fakeicbc.com.cn","icbc.com.cn.example.org","ecitic.com","mall.ecitic.com"):
            with self.subTest(host=h):self.assertFalse(build.match(h,self.data["bank"]))
    def test_payment_separation(self):
        for h in ("alipay.com","api.tenpay.com","jdpay.com","zos.alipayobjects.com"):
            self.assertFalse(build.match(h,self.data["bank"]))
            self.assertTrue(build.match(h,self.data["payment"]))
    def test_general_section_covers_every_bank_domain(self):
        general=build.render(self.data["bank"],"1.0.2","2026-12-07","bank")[0].split("[Rule]",1)[0]
        for key in ("skip-proxy","always-real-ip"):
            line=[l for l in general.splitlines() if l.startswith(key+" ")]
            self.assertEqual(len(line),1,key)
            self.assertTrue(line[0].startswith(key+" = %APPEND% "),key)
            listed=line[0].split("%APPEND% ",1)[1].split(",")
            for row in self.data["bank"]:
                self.assertIn(row["domain"],listed)
                if row["rule_type"]=="DOMAIN-SUFFIX":
                    self.assertIn("*."+row["domain"],listed)
                else:
                    self.assertNotIn("*."+row["domain"],listed)
    def test_payment_module_has_no_general_section(self):
        module=build.render(self.data["payment"],"1.0.2","2026-12-07","payment")[0]
        self.assertNotIn("[General]",module)
    def test_general_section_drift_is_detected(self):
        files=build.outputs(self.data)
        good=files["bank.sgmodule"]
        tampered=good.replace("*."+self.data["bank"][0]["domain"]+",","",1)
        self.assertNotEqual(good,tampered)
        self.assertNotEqual(build.outputs(self.data)["bank.sgmodule"],tampered)
    def test_duplicate_rejected(self):
        self.invalid(lambda d:d["bank"].append(copy.deepcopy(d["bank"][0])))
    def test_empty_reference_rejected(self):
        self.invalid(lambda d:d["bank"][0].update(source_url=""))
    def test_unsupported_rule_type_rejected(self):
        self.invalid(lambda d:d["bank"][0].update(rule_type="DOMAIN-KEYWORD"))
    def test_comment_and_metadata_injection_rejected(self):
        for key,value in (("institution","x\n[MITM]"),("group","x\u2028[MITM]"),("source_url","https://example.org/\nX")):
            self.invalid(lambda d,k=key,v=value:d["bank"][0].update({k:v}))
        self.invalid(lambda d:d.update(version="1.0.1\n[MITM]"))
    def test_unapproved_child_domains_and_public_suffix_rejected(self):
        for value in ("api.icbc.com","com.cn","pingan.com.cn","ecitic.com"):
            self.invalid(lambda d,v=value:d["bank"][0].update(domain=v))
    def test_overlapping_parent_rejected(self):
        self.invalid(lambda d:d["bank"].append(dict(d["bank"][0],domain="new.icbc.com.cn")))
    def test_optimized_python_cannot_disable_validation(self):
        code="import importlib.util,json;"+\
             "s=importlib.util.spec_from_file_location('b',"+repr(str(ROOT/"scripts/build.py"))+");"+\
             "b=importlib.util.module_from_spec(s);s.loader.exec_module(b);"+\
             "d=json.load(open("+repr(str(ROOT/"domains.json"))+",encoding='utf-8'));"+\
             "d['bank'][0]['domain']='api.icbc.com';b.validate(d)"
        r=subprocess.run([sys.executable,"-O","-c",code],capture_output=True,text=True)
        self.assertNotEqual(r.returncode,0);self.assertIn("Excluded domain",r.stderr)
    def test_readonly_check_rejects_file_drift(self):
        with tempfile.TemporaryDirectory(prefix="surge-review-") as temp:
            dest=pathlib.Path(temp)/"release";shutil.copytree(ROOT,dest,ignore=shutil.ignore_patterns("__pycache__"))
            target=dest/"bank.sgmodule";before=target.read_bytes()+b"\nDOMAIN,example.org,DIRECT\n";target.write_bytes(before)
            r=subprocess.run([sys.executable,"-O",str(dest/"scripts/build.py"),"--check"],capture_output=True,text=True)
            self.assertNotEqual(r.returncode,0);self.assertIn("Generated file drifted",r.stderr)
            self.assertEqual(target.read_bytes(),before)
    def test_manifest_includes_each_release_file(self):
        self.assertEqual(len(build.PACK_FILES),len(set(build.PACK_FILES)))
        for name in build.PACK_FILES:self.assertTrue((ROOT/name).is_file(),name)
if __name__=="__main__":unittest.main()
