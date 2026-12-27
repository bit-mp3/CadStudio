from io import BytesIO
from pathlib import Path
import tempfile
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

import autocad
import sheet_plot as plot
import sheet_release as release
import test_release

try:
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import NameObject, DecodedStreamObject, TextStringObject
except ImportError:
    PdfReader = None


def make(width=420, height=297, *, text=b"1 0 0 RG 0 0 m 100 200 l S", date="20260101"):
    pdf = PdfWriter()
    page = pdf.add_blank_page(width=width*72/25.4, height=height*72/25.4)
    if text:
        content = DecodedStreamObject()
        content.set_data(text)
        page[NameObject("/Contents")] = pdf._add_object(content)
    page[NameObject("/LastModfied")] = TextStringObject(date)
    stream = BytesIO()
    pdf.write(stream)
    return stream.getvalue()


@unittest.skipUnless(PdfReader, "Use the verified pypdf wheel from bundle.py on PYTHONPATH")
class PlotTests(unittest.TestCase):
    def test_viewer_does_not_cancel_successful_job(self):
        error=PermissionError()
        error.winerror=32
        temp=Mock()
        temp.name="test"
        temp.cleanup.side_effect=error
        for host in ("autocad","nanocad"):
            with self.subTest(host=host),patch.object(plot.tempfile,"TemporaryDirectory",return_value=temp), \
                    patch.object(plot.time,"sleep"),patch.object(autocad,"CAD_HOST",host), \
                    patch.object(plot,"defer_locked") as later:
                with plot.plot_folder() as root:
                    self.assertEqual(root,Path("test"))
                later.assert_called_once_with(Path("test"))

    def test_deferred_cleaner_respects_modified_files(self):
        folder=Path(self.temp.name)
        pages=[folder/f"{i:04d}.pdf" for i in range(2)]
        for p in pages:
            p.write_bytes(b"test")
        pending={p:plot._file_id(p) for p in pages}
        pages[0].write_bytes(b"replaced")
        other=folder/"unrelated.pdf"
        other.write_bytes(b"other")
        with patch.object(plot.time,"sleep"):
            plot._retry_locked(folder,pending)
        self.assertTrue(pages[0].exists())
        self.assertFalse(pages[1].exists())
        self.assertTrue(other.exists())

    def test_driver_lock_wait_is_bounded_and_only_for_sharing(self):
        error=PermissionError()
        error.winerror=32
        temp=Mock(name="dir")
        temp.name="test"
        with patch.object(plot.tempfile,"TemporaryDirectory",return_value=temp),patch.object(plot.time,"sleep") as pause:
            temp.cleanup.side_effect=[error,error,None]
            with plot.plot_folder() as root:
                self.assertEqual(root,Path("test"))
            self.assertEqual(temp.cleanup.call_count,3)
            self.assertEqual(pause.call_count,2)
            error.winerror=33
            temp.cleanup.side_effect=error
            with patch.object(plot,"defer_locked") as later,plot.plot_folder():
                pass
            later.assert_called_once_with(Path("test"))
            self.assertEqual(temp.cleanup.call_count,6)
            error.winerror=5
            with self.assertRaises(PermissionError),plot.plot_folder():
                pass
            self.assertEqual(temp.cleanup.call_count,7)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.doc = test_release.setup(self)
        self.doc.Layouts = self.doc.Layouts[:3]
        self.storage = Obj(path=Path(self.temp.name))
        self.app = Obj(key="fake-key", storage=self.storage)
        settings = {"BACKGROUNDPLOT":3, "CMDNAMES":""}
        self.doc.SetVariable = settings.__setitem__
        self.doc.GetVariable = lambda key:settings.get(key, "")
        self.doc.Activate = lambda: setattr(self.doc.Application, "ActiveDocument", self.doc)
        self.pdf = make()
        self.doc.Plot = Obj(PlotToFile=Mock(side_effect=lambda path: Path(path).write_bytes(self.pdf)>0))
        data = release.perform(self.app, "list", {})
        self.raw = dict(test_release.request(data, data["rows"][::-1]), mode="pdf", confirm=True, job="1"*32)
        self.manager = plot.Jobs()

    def run_job(self, **opts):
        return self.manager.run(self.app, {**self.raw, **opts})

    def test_plot_fingerprint_ignores_only_independent_legacy_cmap(self):
        from struct import pack
        from pypdf.generic import ArrayObject,DictionaryObject

        def identity(mac=1,unicode=85,encoding="/Identity-H",registry="PDFAUTOCAD",glyph=64):
            font=DecodedStreamObject()
            # Synthetic sfnt. One independent Mac Roman format 6 and a shared Unicode table.
            cmap=(pack(">HH",0,3)+pack(">HHI",0,3,28)+pack(">HHI",1,0,52)+pack(">HHI",3,1,28)+
                  pack(">12H",4,24,0,2,2,0,0,65535,0,65535,unicode,0)+pack(">6H",6,12,0,32,1,mac))
            font.set_data(pack(">I4H",65536,3,32,1,16)+pack(">4sIII",b"cmap",mac,60,len(cmap))+
                          pack(">4sIII",b"head",0,124,54)+pack(">4sIII",b"glyf",glyph,180,4)+
                          cmap+bytes(8)+pack(">I",mac)+bytes(44)+pack(">I",glyph))
            def d(**kw):
                return DictionaryObject({NameObject("/"+k):NameObject(v) if type(v) is str else v
                                         for k,v in kw.items()})
            desc=d(Type="/Font",Subtype="/CIDFontType2",FontDescriptor=d(Type="/FontDescriptor",FontFile2=font),
                   CIDSystemInfo=d(Registry=TextStringObject(registry)))
            parent=d(Type="/Font",Subtype="/Type0",Encoding=encoding,DescendantFonts=ArrayObject([desc]))
            return plot.fingerprint(d(Type="/Page",Resources=d(Font=d(F1=parent))))
        self.assertEqual(identity(),identity(mac=0))
        self.assertNotEqual(identity(),identity(unicode=86))
        self.assertNotEqual(identity(),identity(glyph=65))
        for kw in [dict(encoding="/SomeCMap"),dict(registry="other printer")]:
            self.assertNotEqual(identity(**kw),identity(mac=0,**kw))


    def test_multi_drawing_restores_active_sheet_and_uses_actual_order(self):
        other = Obj(**vars(self.doc))
        other.HWND, other.Name, other.FullName = 99, "Other.dwg", r"C:\projects\Other.dwg"
        other.Activate = lambda: setattr(self.doc.Application, "ActiveDocument", other)
        self.doc.Application.Documents.append(other)
        data = release.perform(self.app, "list", {"all":True})
        selected = [data["rows"][i] for i in [3,5,1]]
        body, mime, count = self.run_job(all=True, **test_release.request(data, selected))
        parsed = PdfReader(BytesIO(body))
        self.assertEqual((mime, count, len(parsed.pages)), ("application/pdf",3,3))
        self.assertEqual(parsed.outline[0].title, other.Name)
        self.assertEqual(parsed.outline[1][1].title, "03 План 03")
        self.assertEqual(self.doc.GetVariable("BACKGROUNDPLOT"), 3)
        self.assertEqual(self.doc.ActiveLayout.Handle, "A")
        self.assertEqual(other.ActiveLayout.Handle, "A")
        self.assertIs(self.doc.Application.ActiveDocument, self.doc)
        self.assertIsNone(self.manager.job)

    def test_changes_only_after_confirmation(self):
        self.assertEqual(self.run_job(changed=True)[2], 3)
        self.assertFalse(plot._history(self.storage))
        self.manager.control(self.storage, self.raw, "accept")
        self.pdf = make(date="20260102")
        self.assertEqual(self.run_job(changed=True, job="2"*32)[2], 0)
        self.pdf = make(text=b"0 1 0 RG 0 0 m 100 200 l S")
        self.assertEqual(self.run_job(changed=True, job="3"*32)[2], 3)
        with self.assertRaises(ValueError):
            self.manager.control(self.storage, self.raw, "accept")

    def test_zip_contains_one_file_per_page_and_valid_names(self):
        data, mime, count = self.run_job(mode="zip")
        self.assertEqual((mime,count), ("application/zip",3))
        with ZipFile(BytesIO(data)) as z:
            self.assertEqual(len(z.namelist()), 3)
            self.assertTrue(z.namelist()[0].startswith("001 Книга 03"))
            self.assertTrue(all(z.read(name)==self.pdf for name in z.namelist()))

    def test_invalid_page_and_size_are_not_issued(self):
        for pdf in [b"invalid", make(text=None), make(text=b"q Q"), make(297,420)]:
            self.pdf = pdf
            with self.assertRaises(autocad.CadError):
                self.run_job()
            self.assertEqual(self.doc.ActiveLayout.Handle, "A")
            self.assertEqual(self.doc.GetVariable("BACKGROUNDPLOT"), 3)
            self.assertFalse(self.manager.pending)
            self.assertIsNone(self.manager.job)

    def test_cancel_between_sheets(self):
        def cancel(path):
            self.manager.control(self.storage, self.raw, "cancel")
            return bool(Path(path).write_bytes(self.pdf))
        self.doc.Plot.PlotToFile.side_effect = cancel
        with self.assertRaisesRegex(autocad.CadError, "остановлен"):
            self.run_job()
        self.doc.Plot.PlotToFile.assert_called_once()
        self.assertEqual(self.doc.GetVariable("BACKGROUNDPLOT"),3)
        self.assertEqual(self.doc.ActiveLayout.Handle, "A")

    def test_continue_inside_same_viewport(self):
        self.doc.MSpace = True
        self.doc.ActivePViewport = Obj(Handle="30F")
        self.run_job()
        self.assertTrue(self.doc.MSpace)
        self.assertEqual(self.doc.ActivePViewport.Handle,"30F")

    def test_physical_printer_never_called(self):
        self.doc.Layouts[1].ConfigName = "Office Printer"
        data = release.perform(self.app,"list",{})
        with self.assertRaisesRegex(autocad.CadError, "PDF"):
            self.run_job(**test_release.request(data,data["rows"]))
        self.doc.Plot.PlotToFile.assert_not_called()

    def test_activation_or_plot_failure_never_commits(self):
        self.doc.Plot.PlotToFile.side_effect = lambda path: False
        with self.assertRaises(autocad.CadError):
            self.run_job()
        self.assertEqual(self.doc.ActiveLayout.Handle,"A")
        self.assertFalse(self.manager.pending)
        self.doc.Plot.PlotToFile.side_effect = RuntimeError("simulate COM")
        with self.assertRaises(RuntimeError):
            self.run_job()
        self.assertEqual(self.doc.GetVariable("BACKGROUNDPLOT"),3)

    def test_checked_limits_and_unconfirmed(self):
        for raw in (dict(confirm=False), dict(job="../blob"), dict(mode="paper")):
            with self.assertRaises(ValueError):
                self.run_job(**raw)
        with patch.object(plot, "MAX_TOTAL", 50), self.assertRaisesRegex(ValueError, "96"):
            self.run_job()
        self.assertFalse(self.manager.pending)
