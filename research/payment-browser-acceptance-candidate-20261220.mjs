export function patchPaymentBrowserAcceptance(text){
 const once=(a,b)=>{if(text.split(a).length!==2)throw Error('Unexpected browser harness context');text=text.replace(a,()=>b)};
 const fence='            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":paystate,"ccn":payccn}));ready("facility")\n            bad="**/web/cms-hospital-payment/shards/payment-mspb-hospital-matched-"+paystate+".json?*"';
 once(fence,`            # Payment history: source-pinned list, exact record, true Back/Forward, and clean exports.
            pk="payment-mspb-hospital";ps="IL";source=paym["sources"][pk]
            ilrows=paydecode(pk,"matched-IL")+paydecode(pk,"unmatched-IL")
            matched=sorted((row for row in ilrows if any("cent" in x.lower() for x in row[1])),
                           key=lambda row:(row[1][payfields[pk].index("Score")],row[0]))
            assert (len(ilrows),len(matched))==(172,52)
            page.goto(BASE+"?utm_source=payment-return-test#hospital-payment?kind="+pk+"&state=IL");ready("hospital-payment")
            payment_result=page.locator("#payment-research-results")
            page.locator("input[name=payment_q]").fill("cent")
            page.locator("select[name=payment_sort]").select_option("field:"+str(payfields[pk].index("Score")))
            page.locator("select[name=payment_association]").select_option("one_exact_ccn_state_candidate")
            page.get_by_role("button",name="Apply payment filters",exact=True).click()
            payment_result.get_by_role("button",name="Next",exact=True).click()
            expect(payment_result.get_by_text("Page 2 of 3",exact=True)).to_be_visible()
            def payment_page_ordinals():
                return [int(x) for x in payment_result.locator("tbody tr td:first-child").all_inner_texts()]
            assert payment_page_ordinals()==[x[0] for x in matched[25:50]]
            remembered=page.url
            assert parse_qs(urlsplit(remembered).fragment.split("?",1)[1])=={"kind":[pk],"state":[ps],"q":["cent"],
                "sort":["field:"+str(payfields[pk].index("Score"))],"association":["one_exact_ccn_state_candidate"],"page":["2"]}
            payment_result.get_by_role("button",name="View payment source row "+str(matched[25][0]),exact=True).click()
            payment_result.get_by_role("link",name="Open exact payment evidence",exact=True).click()
            ready("hospital-payment")
            panel=page.get_by_role("heading",name="Payment source record "+str(matched[25][0]),exact=True).locator("xpath=..")
            expect(panel).to_be_visible()
            exact_hash=urlsplit(page.url).fragment
            expected_exact={"kind":[pk],"state":[ps],"group":[matched[25][2]],"ordinal":[str(matched[25][0])],
                            "edition":["2026-11-12"],"sha":[source["source_sha256"]]}
            assert parse_qs(exact_hash.split("?",1)[1])==expected_exact
            with page.expect_download() as payment_download:
                panel.get_by_role("button",name="Export this payment source record",exact=True).click()
            with open(payment_download.value.path(),newline="",encoding="utf-8") as pay_file:
                row,=csv.DictReader(pay_file)
            assert [row[k] for k in payfields[pk]]==[csv_value(value) for value in matched[25][1]]
            portable=urlsplit(row["Exact payment evidence URL"])
            assert not portable.query and portable.fragment==exact_hash
            page.go_back();ready("hospital-payment")
            expect(payment_result.get_by_text("Page 2 of 3",exact=True)).to_be_visible()
            assert page.url==remembered and payment_page_ordinals()==[x[0] for x in matched[25:50]]
            page.go_forward();ready("hospital-payment")
            expect(page.get_by_role("heading",name="Payment source record "+str(matched[25][0]),exact=True)).to_be_visible()
            page.go_back();ready("hospital-payment")
            page.reload();ready("hospital-payment")
            expect(payment_result.get_by_text("Page 2 of 3",exact=True)).to_be_visible()
            assert page.url==remembered and payment_page_ordinals()==[x[0] for x in matched[25:50]]
            hk="payment-hac";ho,hv,hg=paydecode(hk,"matched-IL")[0]
            hccn=hv[payfields[hk].index("Facility ID")].strip().upper()
            hx="hospital-payment?"+urlencode({"kind":hk,"state":ps,"group":hg,"ordinal":ho,"edition":"2026-11-12",
                                              "sha":paym["sources"][hk]["source_sha256"]})
            page.goto(BASE+"#"+hx);ready("hospital-payment")
            page.get_by_role("link",name="Open matched hospital payment dossier",exact=True).click();ready("facility")
            expect(page.locator('#payment-dossier-content[data-ready="true"][data-kind="payment-hac"]')).to_be_visible()
            assert parse_qs(urlsplit(page.url).fragment.split("?",1)[1])["ccn"]==[hccn]
            page.get_by_role("link",name="Back to research",exact=True).click();ready("hospital-payment")
            assert urlsplit(page.url).fragment==hx
            expect(page.get_by_role("heading",name="Payment source record "+str(ho),exact=True)).to_be_visible()
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":paystate,"ccn":payccn}));ready("facility")
            bad="**/web/cms-hospital-payment/shards/payment-mspb-hospital-matched-"+paystate+".json?*"`);
 return text;
}
