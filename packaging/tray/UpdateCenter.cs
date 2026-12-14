using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;

namespace CadStudio
{
    internal sealed class UpdateCenter : Form
    {
        private readonly TrayStrings t;
        private readonly float scale;
        private readonly Label heading, last, hint;
        private readonly Dictionary<string, Button> buttons = new Dictionary<string, Button>();
        private readonly Dictionary<string, Label> versions = new Dictionary<string, Label>();
        private readonly Dictionary<string, Label> captions = new Dictionary<string, Label>();
        private readonly List<Bitmap> images = new List<Bitmap>();
        private readonly List<Font> fonts = new List<Font>();
        internal readonly CheckBox Automatic;
        internal readonly Button Check, Notes;
        internal event Action<string> Choose;
        internal bool CanExit;

        internal UpdateCenter(TrayStrings strings, bool automatic, float dpi = 0)
        {
            t = strings;
            if (dpi == 0) using (var g = Graphics.FromHwnd(IntPtr.Zero)) dpi = g.DpiX;
            scale = dpi / 96f;
            AutoScaleMode = AutoScaleMode.None;
            ClientSize = new Size(Px(516), Px(465));
            Text = "CadStudio   /   " + t["title"];
            ShowInTaskbar = false;
            ShowIcon = false;
            StartPosition = FormStartPosition.Manual;
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = MinimizeBox = false;
            BackColor = Color.White;
            ForeColor = Art.Ink;
            Font = Type(9.5f);
            KeyPreview = true;
            if (t.Rtl) { RightToLeft = RightToLeft.Yes; RightToLeftLayout = true; }
            Picture("logo",18,16,34);
            heading = Caption("",64,9,259,25,Art.Ink,Type(12,true));
            last = Caption("",64,34,264,22,Art.Muted,Type(8.5f));
            Check = Press(t["check"],333,15,165,36,true);
            Rule(65);
            int y = 66;
            foreach (string id in UpdatePlan.Ids)
            {
                Picture(id,18,y+12,32);
                captions[id] = Caption(t[id],64,y+5,298,23,Art.Ink,Type(10,true));
                versions[id] = Caption("",64,y+28,302,22,Art.Muted,Type(9));
                var current = Caption(t["current"],363,y+11,135,34,Art.Muted,Type(9));
                current.TextAlign = ContentAlignment.MiddleRight;
                var action = Press("",373,y+11,125,34,false);
                action.Tag = current;
                action.Click += (sender,e) => { if (Choose != null) Choose(id); };
                buttons.Add(id,action);
                y += 56;
                Rule(y-1);
            }
            hint = Caption("",18,352,480,42,Art.Muted,Type(9));
            Rule(400);
            Automatic = new CheckBox { Text=t["auto"], Checked=automatic, Cursor=Cursors.Hand };
            Add(Automatic,18,415,214,34);
            Notes = Press(t["notes"],234,415,93,34,false);
            var hide = Press(t["hide"],334,415,164,34,false);
            hide.Click += (sender,e) => Hide();
            FormClosing += (sender,e) => {
                if (!CanExit && e.CloseReason == CloseReason.UserClosing) { e.Cancel = true; Hide(); }
            };
            KeyDown += (sender,e) => { if (e.KeyCode == Keys.Escape) { Hide(); e.Handled = true; } };
        }

        private int Px(int units) { return (int)Math.Round(units * scale); }
        private Font Type(float size, bool bold = false)
        {
            var font = new Font("Segoe UI",size * 96f / 72f * scale,bold ? FontStyle.Bold : FontStyle.Regular,GraphicsUnit.Pixel);
            fonts.Add(font);
            return font;
        }

        private void Add(Control control, int x, int y, int w, int h)
        {
            control.SetBounds(Px(x),Px(y),Px(w),Px(h));
            Controls.Add(control);
        }
        private void Picture(string id, int x, int y, int size)
        {
            var image = Art.Glyph(id,Px(size));
            images.Add(image);
            Add(new PictureBox { Image=image, TabStop=false, AccessibleRole=AccessibleRole.Graphic, AccessibleName=t[id] },
                x,y,size,size);
        }
        private Label Caption(string text,int x,int y,int w,int h,Color color,Font font)
        {
            var label = new Label { Text=text, ForeColor=color, Font=font, TextAlign=ContentAlignment.MiddleLeft,
                UseMnemonic=false, AutoEllipsis=true };
            Add(label,x,y,w,h);
            return label;
        }
        private Button Press(string text,int x,int y,int w,int h,bool primary)
        {
            var b = new Button { Text=text, Cursor=Cursors.Hand, FlatStyle=FlatStyle.Flat,
                UseVisualStyleBackColor=false, UseMnemonic=false, BackColor=primary ? Art.Blue : Color.White,
                ForeColor=primary ? Color.White : Art.Blue };
            b.FlatAppearance.BorderColor = primary ? Art.Blue : Art.Border;
            Add(b,x,y,w,h);
            return b;
        }
        private void Rule(int y) { Add(new Label { BackColor=Art.Border },0,y,516,1); }

        internal void Present()
        {
            if (!Visible)
            {
                var area = Screen.FromPoint(Cursor.Position).WorkingArea;
                Location = new Point(Math.Max(area.Left,area.Right - Width - Px(12)),
                    Math.Max(area.Top,area.Bottom - Height - Px(12)));
                Show();
            }
            Activate();
            BringToFront();
        }

        internal void Notice(string key)
        {
            hint.Text = t[key];
            hint.ForeColor = key == "noInternet" ? Art.Muted :
                (key == "ready" || key == "updated" || key == "coreFirst" ||
                 key == "installing" || key == "opening" ? Art.Blue : Color.FromArgb(153,63,12));
        }

        internal void Render(UpdatePlan plan, Preferences settings, bool busy, string message)
        {
            string key = plan.Broken ? "repair" : plan.Manifest == null ? "noCheck" :
                plan.Offers.Count == 0 ? "latest" : "available";
            heading.Text = t[busy && message == "checking" ? "checking" : key];
            var when = settings.LastCheck();
            last.Text = when == "" ? "CadStudio" : t["last"] + "   " + when;
            Check.Enabled = !busy;
            foreach (var id in UpdatePlan.Ids)
            {
                var action = buttons[id];
                FeedPackage offer;
                bool can = plan.Offers.TryGetValue(id,out offer);
                bool ready = plan.Ready.Contains(id);
                var value = plan.Installed[id] ?? "?";
                if (can)
                {
                    value += "   →   " + offer.Version + "      " + (offer.Bytes < 1048576
                        ? Math.Ceiling(offer.Bytes / 1024d).ToString("0") + " " + t["kb"]
                        : (offer.Bytes/1048576d).ToString("0.0") + " " + t["mb"]);
                }
                versions[id].Text = "\u200e" + value;
                versions[id].ForeColor = can ? Art.Blue : Art.Muted;
                action.Visible = can;
                action.Enabled = can && !busy;
                ((Label)action.Tag).Visible = !can && plan.Installed[id] != null;
                action.Text = ready ? t["install"] : t["get"];
                action.AccessibleName = action.Text + " " + captions[id].Text + " " + value;
                action.BackColor = ready ? Art.Blue : Art.Soft;
                action.ForeColor = ready ? Color.White : Art.Blue;
                action.FlatAppearance.BorderColor = action.BackColor;
            }
            Notice(!String.IsNullOrEmpty(message) && message != "checking" ? message :
                plan.Broken ? "repair" : plan.Ready.Count > 0 ? "ready" :
                plan.Full ? "coreFirst" : "noInternet");
        }

        internal void Progress(string id, int percent)
        {
            buttons[id].Text = percent.ToString() + " %";
        }

        protected override void Dispose(bool disposing)
        {
            base.Dispose(disposing);
            if (!disposing) return;
            foreach (var img in images) img.Dispose();
            foreach (var font in fonts) font.Dispose();
        }
    }
}
