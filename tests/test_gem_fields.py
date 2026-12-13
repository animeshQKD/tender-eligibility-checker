"""gem_fields.py: GeM's labelled fields from table rows (rows written here, shaped like those PyMuPDF
gave for three real bids in Phase 0; no third-party document in the repo)."""
import pymupdf

import gem_fields as G

PUA = "\ue001"      # a glyph with no real character, as in some GeM files


def test_english_part():
    assert G.english_part("बिड संख्या/Bid Number") == "Bid Number"
    assert G.english_part(f"{PUA}बड सं{PUA}या/Bid Number") == "Bid Number"
    assert G.english_part("बड सं>या/Bid Number") == "Bid Number"                      # stray mark
    assert G.english_part("मंत्रालय/राज्य का नाम/Ministry/State Name") == "Ministry/State Name"
    assert G.english_part("बिडर का न्यूनतम औसत वार्षिक टर्नओवर (3 वर्ष2 का) /Minimum Average Annual "
                          "Turnover of the bidder (For 3 Years)") == \
        "Minimum Average Annual Turnover of the bidder (For 3 Years)"                  # a stray digit in the Hindi
    assert G.english_part("ईपीबीजी प्रतिशत (%)/ePBG Percentage(%)") == "ePBG Percentage(%)"   # Phase 0's error
    assert G.english_part("अपेक्षित अनुभव के वर्ष/%Years of Past Experience") == "Years of Past Experience"
    assert G.english_part("संदर्भ मेनू ह/ै Do you want to show documents") == "Do you want to show documents"
    assert G.english_part("Bid End Date/Time") == "Bid End Date/Time"                  # no Hindi: unchanged
    assert G.english_part("केवल हिंदी") == ""
    assert G.english_part("लाभार्थी b /Beneficiary :") == "Beneficiary :"           # stray letters of a bad font
    assert G.english_part("क्रेता द्वारा जोड़ी गई शर्तें i/Buyer Added Bid Specific Terms") == \
        "Buyer Added Bid Specific Terms"
    assert G.english_part("मूल्य/ N/A") == "N/A"                                     # an English 'N/A' kept


def test_one_row_per_field():
    rows = [["बिड विवरण/Bid Details", ""],
            ["बिड बंद होने की तारीख/समय /Bid End Date/Time", "02-03-2026 17:00:00"],
            ["बिड पेशकश वैधता (बंद होने की तारीख से)/Bid Offer Validity (From End Date)", "180 (Days)"],
            ["", ""],
            ["बिडर का न्यूनतम औसत वार्षिक टर्नओवर (3 वर्ष का) /Minimum Average Annual Turnover of the bidder (For 3 Years)",
             "50 Lakh (s)"]]
    f = G.fields_from_rows(rows, page=1, table=1)
    assert [(x.key, x.label, x.value, x.rows) for x in f] == [
        (None, "Bid Details", "", [1]),
        ("bid_end", "Bid End Date/Time", "02-03-2026 17:00:00", [2]),
        ("bid_validity", "Bid Offer Validity (From End Date)", "180 (Days)", [3]),
        ("min_avg_turnover", "Minimum Average Annual Turnover of the bidder (For 3 Years)", "50 Lakh (s)", [5])]
    assert f[1].where == "page 1, table 1, row 2"


def test_a_label_cut_over_several_rows():
    rows = [["एमएसई खरीद वरीयता/MSE Purchase Preference", "Yes"],
            ["सूक्ष्म और लघु उद्यम मूल उपकरण निर्माताओं को खरीद में", ""],          # Hindi only
            ["प्राथमिकता, यदि उनका मूल्य L1+X% तक की सीमा में हो/", "15"],             # Hindi, the value
            ["Purchase Preference to MSE OEMs available upto price within L1+X%", ""],   # the English
            ["सूक्ष्म और लघु उद्यम को खरीद में प्राथमिकता के लिए बिड", ""],
            ["की मात्रा का अधिकतम प्रतिशत/ Maximum", "100"],
            ["Percentage of Bid quantity for MSE purchase preference", ""]]
    f = G.fields_from_rows(rows, page=3, table=1)
    assert [(x.key, x.value, x.rows) for x in f] == [
        ("mse_purchase_preference", "Yes", [1]), ("mse_price_margin", "15", [2, 3, 4]),
        ("mse_max_quantity_percent", "100", [5, 6, 7])]
    assert f[2].label == "Maximum Percentage of Bid quantity for MSE purchase preference"
    assert f[2].where == "page 3, table 1, rows 5-7"


def test_the_end_of_a_label_alone_on_a_row():
    rows = [["एडवाइजर बैंक/Advisory Bank", "State Bank of India"],
            ["ईपीबीजी प्रतिशत (%)/ePBG Percentage(%)", "5.00"],
            ["ईपीबीजी की आवश्यक अवधि (माह) /Duration of ePBG", "26"],
            ["required (Months).", ""]]
    f = G.fields_from_rows(rows, page=2, table=3)
    assert [(x.key, x.label, x.value) for x in f] == [
        ("advisory_bank", "Advisory Bank", "State Bank of India"),
        ("epbg_percent", "ePBG Percentage(%)", "5.00"),
        ("epbg_months", "Duration of ePBG required (Months).", "26")]


def test_english_only_rows_and_a_new_label():
    rows = [["Bid End Date/Time", "02-03-2026 17:00:00"], ["EMD Amount", "170000"],
            ["नया लेबल/A Label Not Seen Before", "x"]]
    f = G.fields_from_rows(rows)
    assert [(x.key, x.value) for x in f] == [("bid_end", "02-03-2026 17:00:00"), ("emd_amount", "170000"),
                                             (None, "x")]


def test_read_a_synthetic_pdf(tmp_path):
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((300, 50), "Bid Number: GEM/2026/B/7268408", fontsize=9)
    p.insert_text((300, 62), "Dated: 20-02-2026", fontsize=9)
    rows = [("Bid End Date/Time", "02-03-2026 17:00:00"), ("Contract Period", "2 Year(s)"),
            ("Minimum Average Annual Turnover of the bidder (For 3 Years)", "50 Lakh (s)")]
    for i, (label, value) in enumerate(rows):
        y = 100 + 30 * i
        for x0, x1, text in ((40, 330, label), (330, 560, value)):
            p.draw_rect(pymupdf.Rect(x0, y, x1, y + 30), color=(0, 0, 0), width=0.8)
            p.insert_text((x0 + 4, y + 19), text, fontsize=9)
    path = tmp_path / "bid.pdf"
    d.save(path)
    r = G.read_gem_fields(pymupdf.open(path))
    assert (r["bid_number"], r["dated"]) == ("GEM/2026/B/7268408", "20-02-2026")
    assert [(f.key, f.value, f.page) for f in r["fields"]] == [
        ("bid_end", "02-03-2026 17:00:00", 1), ("contract_period", "2 Year(s)", 1),
        ("min_avg_turnover", "50 Lakh (s)", 1)]


def test_a_specification_table():
    rows = [["विनिर्देश/Specification", "मूल्य/ Values"],
            ["कार्यालय की भौगोलिक उपस्थिति आवश्यक है/Is the Geographical presence of the Service Provider's "
             "office required in the consignee's State", "Yes"],
            ["राज्यों के नाम/Name of states/ UT for geographical presence is required", "Kerala"]]
    f = G.fields_from_rows(rows, page=5, table=1)
    assert [(x.key, x.label, x.value) for x in f] == [
        (None, "Specification", ""),                                      # the table's own heading row
        ("office_presence_required",
         "Is the Geographical presence of the Service Provider's office required in the consignee's State", "Yes"),
        ("office_presence_states", "Name of states/ UT for geographical presence is required", "Kerala")]
    assert f[2].cells == [["राज्यों के नाम/Name of states/ UT for geographical presence is required", "Kerala"]]


def test_a_heading_has_no_key():
    f = G.fields_from_rows([["बिड विवरण/Bid Details", ""], ["Past Performance", ""]])
    assert [(x.key, x.label, x.value) for x in f] == [(None, "Bid Details", ""), (None, "Past Performance", "")]


def test_english_only_rows_after_a_heading():
    rows = [["Addon(s)", ""], ["Additional Details", ""], ["Title for Optional Allowances 1", ""],
            ["Designation", "Data Entry Operator"]]
    assert [(x.label, x.value) for x in G.fields_from_rows(rows)] == [
        ("Addon(s)", ""), ("Additional Details", ""), ("Title for Optional Allowances 1", ""),
        ("Designation", "Data Entry Operator")]


def test_the_emd_amount_is_read_from_the_text_when_no_table_holds_it():
    import pymupdf
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((300, 50), "Bid Number: GEM/2026/B/1234567", fontsize=9)
    p = d.new_page()
    p.insert_text((40, 60), "/EMD Amount", fontsize=9)            # (the Hindi part is left out here)
    p.insert_text((40, 75), "200000", fontsize=9)
    p.insert_text((40, 90), "/ePBG Detail", fontsize=9)
    from gem_fields import read_gem_fields
    r = read_gem_fields(d)
    (f,) = [x for x in r["fields"] if x.key == "emd_amount"]
    assert (f.label, f.value, f.page, f.table) == ("EMD Amount", "200000", 2, 0)


def test_a_label_whose_hindi_was_on_the_row_before_loses_its_slash():
    rows = [["अनुमानित निविदा मूल्य", ""], ["/ Estimated Bid Value in INR (Inclusive of all taxes)", "4500000"]]
    f = G.fields_from_rows(rows)
    assert [(x.label, x.value, x.key) for x in f] == [
        ("Estimated Bid Value in INR (Inclusive of all taxes)", "4500000", "estimated_value")]


def test_an_amount_that_lost_its_decimal_point_in_the_table_is_read_from_the_page():
    import pymupdf
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Estimated Bid Value in INR (Inclusive of all", fontsize=10)
    page.insert_text((72, 86), "taxes)", fontsize=10)
    page.insert_text((72, 100), "1234567.89", fontsize=10)
    page.insert_text((72, 114), "EMD Amount 50000", fontsize=10)
    lost = G.Field("Estimated Bid Value in INR (Inclusive of all taxes)", "123456789 .", 1, 1, key="estimated_value")
    other = G.Field("EMD Amount", "60000", 1, 1, key="emd_amount")       # other digits: left as the table gave
    G._mend_amounts([lost, other], doc)
    assert (lost.value, other.value) == ("1234567.89", "60000")
