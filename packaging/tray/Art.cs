using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Runtime.InteropServices;

namespace CadStudio
{
    internal static class Art
    {
        internal static readonly Color Ink = Color.FromArgb(29, 42, 64);
        internal static readonly Color Blue = Color.FromArgb(28, 83, 181);
        internal static readonly Color Soft = Color.FromArgb(236, 242, 254);
        internal static readonly Color Muted = Color.FromArgb(80, 95, 119);
        internal static readonly Color Border = Color.FromArgb(219, 226, 238);
        internal static readonly Color Wash = Color.FromArgb(245, 248, 252);

        internal static Bitmap Glyph(string id, int size)
        {
            var bmp = new Bitmap(size, size);
            using (var g = Graphics.FromImage(bmp))
            using (var pen = new Pen(Blue, 1.45f))
            {
                g.SmoothingMode = SmoothingMode.AntiAlias;
                g.ScaleTransform(size/32f, size/32f);
                pen.LineJoin = LineJoin.Round;
                pen.StartCap = pen.EndCap = LineCap.Round;
                if (id == "logo" || id == "news")
                {
                    g.Clear(Blue);
                    pen.Color = Color.White;
                    pen.Width = 3;
                    g.DrawLines(pen, new[] { new Point(24,8),new Point(8,8),new Point(8,24),new Point(24,24) });
                    g.DrawLine(pen,15,16,23,16);
                    if (id == "news")
                    {
                        using (var dot = new SolidBrush(Color.FromArgb(255,183,63)))
                            g.FillEllipse(dot,19,0,13,13);
                    }
                    return bmp;
                }
                g.Clear(Soft);
                switch (id)
                {
                    case "sheets":
                        g.DrawRectangle(pen, 6, 8, 20, 16);
                        g.DrawLine(pen,10,8,10,24);
                        g.DrawRectangle(pen,16,19,10,5);
                        g.DrawLine(pen,19,19,19,24);
                        break;
                    case "ventilation":
                        g.DrawLine(pen,6,12,17,12);
                        g.DrawArc(pen,14,6,6,6,90,-270);
                        g.DrawLine(pen,9,16,23,16);
                        g.DrawArc(pen,20,10,6,6,90,-230);
                        g.DrawLine(pen,6,20,18,20);
                        g.DrawArc(pen,15,20,6,6,-90,250);
                        break;
                    case "areas":
                        g.DrawLines(pen, new[] { new Point(7,7),new Point(25,7),new Point(25,17),
                            new Point(18,17),new Point(18,25),new Point(7,25),new Point(7,7) });
                        g.DrawLine(pen,11,20,20,11);
                        g.DrawLine(pen,16,11,20,11);
                        g.DrawLine(pen,20,11,20,15);
                        break;
                    case "languages":
                        g.DrawEllipse(pen,6,6,20,20);
                        g.DrawEllipse(pen,12,6,8,20);
                        g.DrawLine(pen,6,16,26,16);
                        break;
                    default:
                        g.DrawPolygon(pen, new[] { new Point(6,11),new Point(16,6),new Point(26,11),new Point(16,16) });
                        for (int y=16; y<=21; y+=5)
                            g.DrawLines(pen,new[] { new Point(6,y),new Point(16,y+5),new Point(26,y) });
                        break;
                }
            }
            return bmp;
        }

        [DllImport("user32.dll")] private static extern bool DestroyIcon(IntPtr icon);
        internal static Icon Logo(bool news)
        {
            using (var bitmap = Glyph(news ? "news" : "logo",32))
            {
                var handle = bitmap.GetHicon();
                try { using (var image = Icon.FromHandle(handle)) return (Icon)image.Clone(); }
                finally { DestroyIcon(handle); }
            }
        }

#if BUILD_ICON
        public static void Main(string[] args)
        {
            using (var icon = Logo(false))
            using (var file = File.Create(args[0])) icon.Save(file);
        }
#endif
    }
}
