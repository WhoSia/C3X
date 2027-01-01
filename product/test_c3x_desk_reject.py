"""Only synthetic text/metadata; no manuscript or identity in fixtures."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import shutil
import unittest
from unittest.mock import patch

import c3x_desk_reject as gate

CLEAN = "Author: Anonymous\nGenerative AI was used for editing. p = 0.04 suggests a difference."
META = "Author: Anonymous\nCreator: LaTeX\nProducer: pdfTeX\nPages: 20\n"
XMP = '<x:xmpmeta xmlns:x="urn:x" xmlns:dc="urn:dc"><dc:creator>Anonymous</dc:creator></x:xmpmeta>'

def _pdf(page_count, author, xmp):
    # Minimal generated PDF, stored only inside TemporaryDirectory.
    kids = " ".join(f"{i} 0 R" for i in range(3, 3 + page_count))
    info_id = 3 + page_count
    meta_id = info_id + 1
    objects = [
        f"<< /Type /Catalog /Pages 2 0 R /Metadata {meta_id} 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {page_count} >>",
    ] + ["<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] >>"] * page_count
    objects += [f"<< /Author ({author}) /Creator (LaTeX) /Producer (pdfTeX) >>",
                f"<< /Type /Metadata /Subtype /XML /Length {len(xmp)} >>\nstream\n{xmp}\nendstream"]
    data = b"%PDF-1.4\n"
    offsets = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{i} 0 obj\n{obj}\nendobj\n".encode()
    xref = len(data)
    data += f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{off:010d} 00000 n \n".encode() for off in offsets[1:])
    return data + f"trailer\n<< /Size {len(offsets)} /Root 1 0 R /Info {info_id} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()

class DeskRejectTests(unittest.TestCase):
    def test_seven_text_positive_cases(self):
        variants = {
            "GITHUB_OWNER": CLEAN + "\nhttps://github." + "com/synthetic-account/demo",
            "LOCAL_PATH": CLEAN + "\n/" + "home/" + "synthetic/demo",
            "SELF_CITATION": CLEAN + "\nOur previous work.",
            "BORDERLINE_P": CLEAN + "\nThis confirms the result.",
            "AI_DISCLOSURE": "Author: Anonymous\nNo declaration here.",
            "AI_CONTRADICTION": CLEAN + "\nNo AI used.",
            "AUTHOR_IDENTITY": CLEAN + "\n" + r"\newcommand{\OWNER}{Synthetic Identity}",
        }
        for key, payload in variants.items():
            with self.subTest(check=key):
                self.assertEqual(gate.text_checks(payload, True)[key], "FAIL")

    def test_five_pdf_positive_cases(self):
        variants = {
            "PDF_AUTHOR": (META.replace("Author: Anonymous", "Author: Synthetic Identity"), XMP),
            "PDF_CREATOR": (META.replace("Creator: LaTeX", "Creator: Synthetic Identity"), XMP),
            "PDF_PRODUCER": (META.replace("Producer: pdfTeX", "Producer: Synthetic Identity"), XMP),
            "PDF_XMP": (META, XMP.replace("Anonymous", "Synthetic Identity")),
            "PDF_PAGES": (META.replace("Pages: 20", "Pages: 21"), XMP),
        }
        for key, (info, metadata) in variants.items():
            with self.subTest(check=key):
                self.assertEqual(gate.pdf_checks(info, metadata, "")[key], "FAIL")

    def test_xdvipdfmx_producer_is_a_generic_tool(self):
        # tectonic writes "xdvipdfmx (0.1)"; it is a TeX tool, not an identity.
        for producer in ("xdvipdfmx (0.1)", "xdvipdfmx", "pdfTeX 3.14159265"):
            info = META.replace("Producer: pdfTeX", f"Producer: {producer}")
            with self.subTest(producer=producer):
                self.assertEqual(gate.pdf_checks(info, XMP, "")["PDF_PRODUCER"], "PASS")
        self.assertEqual(gate.pdf_checks(META.replace("Producer: pdfTeX", "Producer: Synthetic Identity"), XMP, "")["PDF_PRODUCER"], "FAIL")

    def test_all_twelve_clean(self):
        checks = gate.text_checks(CLEAN, True) | gate.pdf_checks(META, XMP, "")
        self.assertEqual(len(checks), 12)
        self.assertEqual(set(checks.values()), {"PASS"})
        self.assertEqual(set(gate.text_checks("No AI used.", False).values()), {"PASS"})

    def test_ai_assistants_phrasing_is_disclosure(self):
        for text in ("AI assistants were used as tools.", "AI assistant was used for editing.",
                     "We used an AI assistant for the code.", "AI tools were used."):
            with self.subTest(text=text):
                got = gate.text_checks(text, True)
                self.assertEqual(got["AI_DISCLOSURE"], "PASS")
                self.assertEqual(got["AI_CONTRADICTION"], "PASS")
        neg = gate.text_checks("AI assistants were not used for the analysis.", False)
        self.assertEqual(neg["AI_DISCLOSURE"], "PASS")
        self.assertEqual(neg["AI_CONTRADICTION"], "PASS")
        self.assertEqual(gate.text_checks("AI assistants were not used for the analysis.", True)["AI_CONTRADICTION"], "FAIL")
        self.assertEqual(gate.text_checks("AI assistants were used as tools.", False)["AI_CONTRADICTION"], "FAIL")

    def test_borderline_p_negation_and_count_verdict_false_positives(self):
        clean = ("p = 0.04 does not confirm the effect.",
                 "The difference was not confirmed at p = 0.04.",
                 "The data are not conclusive (p = 0.04).",
                 "p = 0.04 is never demonstrated by this design.",
                 "LINES confirmed 27 of 56 and BLIND 19 of 56; exact McNemar p = 0.039.",
                 "a random reply confirms 0 of 30. A replication gives 19 and 27 of 56 (p = 0.039).")
        for text in clean:
            with self.subTest(text=text):
                self.assertEqual(gate.text_checks(text, True)["BORDERLINE_P"], "PASS")
        flagged = ("This confirms p = 0.04.",
                   "p = 0.04 demonstrates the effect.",
                   "The effect is confirmed (p = 0.04).",
                   "p = 0.039 proved the difference between the arms.")
        for text in flagged:
            with self.subTest(text=text):
                self.assertEqual(gate.text_checks(text, True)["BORDERLINE_P"], "FAIL")

    def test_boundaries_and_paths(self):
        for value in ("0.029", "0.050"):
            self.assertEqual(gate.text_checks(CLEAN.split(" p =")[0] + f" p = {value} proves.", True)["BORDERLINE_P"], "PASS")
        for value in ("0.03", "0.049"):
            self.assertEqual(gate.text_checks(f"p = {value} demonstrates.", True)["BORDERLINE_P"], "FAIL")
        self.assertEqual(gate.text_checks("This confirms p = 0.04.", True)["BORDERLINE_P"], "FAIL")
        self.assertEqual(gate.text_checks("p = 0.04 " + "." * 201 + " confirms.", True)["BORDERLINE_P"], "PASS")
        for path in ("/" + "Users/" + "synthetic", "C:" + chr(92) + "synthetic", "file:" + "//synthetic"):
            self.assertEqual(gate.text_checks(path, True)["LOCAL_PATH"], "FAIL")
        self.assertEqual(gate.text_checks(CLEAN + " https://example.org", True)["LOCAL_PATH"], "PASS")
        self.assertEqual(gate.text_checks(CLEAN + " https://github." + "com/library/project", True, ["library"])["GITHUB_OWNER"], "PASS")

    def test_missing_and_malformed_pdf_tools(self):
        self.assertEqual(set(gate.pdf_checks(None, None, None).values()), {"SKIPPED"})
        self.assertEqual(gate.pdf_checks(META, None, "")["PDF_XMP"], "SKIPPED")
        self.assertEqual(gate.pdf_checks(META, XMP, None)["PDF_XMP"], "SKIPPED")
        self.assertEqual(gate.pdf_checks(META, "<broken>", "")["PDF_XMP"], "FAIL")
        self.assertEqual(gate.pdf_checks(META, "", XMP.replace("Anonymous", "Synthetic Identity"))["PDF_XMP"], "FAIL")

    @unittest.skipUnless(shutil.which("pdfinfo") and shutil.which("strings"), "PDF tools unavailable")
    def test_real_pdf_commands_on_generated_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.pdf"
            path.write_bytes(_pdf(20, "Anonymous", XMP))
            self.assertEqual(set(gate.inspect(path, False).values()), {"PASS"})
            path.write_bytes(_pdf(21, "Synthetic Identity", XMP.replace("Anonymous", "Synthetic Identity")))
            checks = gate.inspect(path, False)
            for key in ("PDF_AUTHOR", "PDF_XMP", "PDF_PAGES"):
                self.assertEqual(checks[key], "FAIL")

    def test_cli_status_and_no_private_echo(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.md"
            path.write_text(CLEAN, encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(gate.main([str(path), "--ai-assisted", "true"]), 0)
            self.assertEqual(json.loads(output.getvalue())["status"], "PASS")
            path = Path(folder) / "sample.pdf"
            path.touch()
            with patch.object(gate, "_command", return_value=None), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(gate.main([str(path), "--ai-assisted", "false"]), 2)
            self.assertEqual(json.loads(output.getvalue())["status"], "SKIPPED")
            self.assertNotIn(folder, output.getvalue())

if __name__ == "__main__":
    unittest.main()
