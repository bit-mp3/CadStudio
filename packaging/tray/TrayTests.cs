using System;
using System.IO;
using System.Linq;
using System.Windows.Forms;
using System.Drawing;
using System.Drawing.Imaging;

namespace CadStudio
{
    internal static class TrayTests
    {
        private static int total;
        private static void Assert(bool value,string label)
        {
            if (!value) throw new Exception(label);
            total++;
        }

        private static void Mark(string dir,string id,string version)
        {
            var path = id=="core" ? Path.Combine(dir,"CadStudio.version") :
                Path.Combine(dir,"Contents","modules",id+".version");
            File.WriteAllText(path,version);
        }

        private static FeedManifest Sample(string core,string ventilation,string sheets)
        {
            return new FeedManifest {
                Release=ventilation,Core=core,
                Packages=UpdatePlan.Ids.Select(id => new FeedPackage {
                    Id=id, Version=id=="ventilation" ? ventilation : id=="sheets" ? sheets : core,
                    Bytes=id=="ventilation" ? 1789210 : 1392111, Sha256=new string('a',64)
                }).ToArray()
            };
        }

        private static void Picture(UpdateCenter form,string file)
        {
            var handle = form.Handle;
            foreach (Control child in form.Controls) handle = child.Handle;
            using (var bitmap = new Bitmap(form.Width,form.Height))
            {
                form.DrawToBitmap(bitmap,new Rectangle(0,0,bitmap.Width,bitmap.Height));
                var rect = new Rectangle((form.Width-form.ClientSize.Width)/2,
                    form.Height-form.ClientSize.Height-(form.Width-form.ClientSize.Width)/2,
                    form.ClientSize.Width,form.ClientSize.Height);
                using (var cropped = bitmap.Clone(rect,bitmap.PixelFormat))
                    cropped.Save(file,ImageFormat.Png);
            }
        }

        [STAThread]
        public static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            string baseDir = args[0], dir = Path.Combine(baseDir,Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(Path.Combine(dir,"Contents","modules"));
            var prefs = Preferences.Load(dir);
            var now = DateTime.UtcNow;
            Assert(prefs.Due(now),"new");
            prefs.Attempt = prefs.Success = now.Ticks;
            Assert(!prefs.Due(now.AddHours(23)) && prefs.Due(now.AddDays(1)),"daily");
            prefs.Automatic = false;
            Assert(prefs.Save(dir) && !Preferences.Load(dir).Due(now.AddDays(5)),"manual");
            prefs.Automatic = true;
            prefs.Notified = "1.7.1";
            Assert(prefs.Save(dir) && Preferences.Load(dir).Notified == prefs.Notified,"persist");
            File.WriteAllText(Path.Combine(dir,"preferences.json"),"!");
            Assert(Preferences.Load(dir).Automatic,"malformed");
            foreach (var json in new[] { "{\"Automatic\":\"bad\"}", "{\"Attempt\":\"bad\"}" })
            {
                File.WriteAllText(Path.Combine(dir,"preferences.json"),json);
                Assert(Preferences.Load(dir).Automatic,"wrong preference type");
            }
            var remote = Sample("1.7.0","1.7.1","1.7.1");
            var latest = Sample("1.7.0","1.7.0","1.7.0");
            Assert(new UpdatePlan(dir,remote,null).Broken,"no markers");
            foreach (var id in UpdatePlan.Ids) Mark(dir,id,"1.7.0");
            Assert(new UpdatePlan(dir,null,null).Offers.Count == 0,"no network");
            Assert(new UpdatePlan(dir,latest,null).Offers.Count == 0,"fresh");
            var pending = new UpdatePlan(dir,remote,null);
            Assert(!pending.Full && pending.Offers.Count==2 && pending.Offers.ContainsKey("sheets")
                && pending.Offers.ContainsKey("ventilation"),"select modules");
            var full = new UpdatePlan(dir,Sample("1.8.0","1.8.0","1.8.0"),null);
            Assert(full.Full && full.Offers.Count==1,"full version only");
            Mark(dir,"ventilation","1.7.1");
            Assert(new UpdatePlan(dir,remote,null).Offers.Count==1,"one left");
            Mark(dir,"ventilation","1.9.0");
            Assert(new UpdatePlan(dir,Sample("1.8.0","1.8.0","1.8.0"),null).Broken,"no downgrade");
            Mark(dir,"ventilation","01.7.0");
            Assert(new UpdatePlan(dir,remote,null).Broken,"malformed marker");
            Mark(dir,"ventilation","1.7.0");
            Mark(dir,"core","1.8.0");
            Assert(new UpdatePlan(dir,remote,null).Offers.Count==0,"old remote");
            Mark(dir,"core","1.7.0");
            foreach (var lang in "ru en zh fr es de pt hi ar bn ur".Split(' '))
            foreach (var dpi in new[] {96,144})
            {
                var t = new TrayStrings(lang);
                using (var form = new UpdateCenter(t,true,dpi))
                {
                    pending.Ready.Clear();
                    form.Render(pending,prefs,true,"checking");
                    Assert(!form.Check.Enabled,lang+" busy");
                    form.Render(pending,prefs,false,"");
                    Assert(form.Check.Enabled && form.Controls.OfType<Button>()
                        .Count(c=>c.Enabled && c.Text==t["get"])==2,lang+" available");
                    if (dpi==96 && lang=="ru") Picture(form,Path.Combine(baseDir,"report.png"));
                    pending.Ready.Add("ventilation");
                    form.Render(pending,prefs,false,"ready");
                    Assert(form.Controls.OfType<Button>().Count(c=>c.Enabled && c.Text==t["install"])==1,lang+" offline");
                    foreach (var b in form.Controls.OfType<Button>().Where(b=>b.Enabled))
                    {
                        var w=TextRenderer.MeasureText(b.Text,b.Font).Width;
                        Assert(w<=b.Width,lang+" "+b.Text+" "+w+"/"+b.Width);
                    }
                    if (lang=="ru" || lang=="en" || lang=="ar")
                        Picture(form,Path.Combine(baseDir,lang+dpi+".png"));
                    form.Render(new UpdatePlan(dir,latest,null),prefs,false,"");
                    Assert(!form.Controls.OfType<Button>().Any(c=>c.Enabled && c.Tag!=null),lang+" no actions");
                    if (lang=="ru" && dpi==96) Picture(form,Path.Combine(baseDir,"latest.png"));
                }
            }
            Console.WriteLine("PASS {0} checks, 11 languages, 96 and 144 DPI.",total);
        }
    }
}
