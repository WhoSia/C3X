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

