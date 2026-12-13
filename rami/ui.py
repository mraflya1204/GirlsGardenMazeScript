"""R.A.M.I.'s widgets, drawn with Pillow (Tk itself has no rounded corners, glow or alpha).

  Card        a rounded "glass" card with a thin light edge and a soft pink glow; put
              widgets into card.body
  PillButton  a pill-shaped button (primary pink / outlined / quiet) with hover, press and
              a readable disabled state whose tooltip says why
  Badge       a pill-shaped label (the status pill, chips)
  Tooltip     a small hint that appears when the pointer rests on a widget
  pop()       a short "pop" of a label (numbers going up); skipped with reduced motion

Every colour, size and font comes from rami/theme.py.
"""
import tkinter as tk

from PIL import Image, ImageDraw, ImageFilter, ImageTk

from . import theme as T

SS = 3  # supersampling: shapes are drawn 3x larger and scaled down (smooth edges)
_cache = {}


def shape(w, h, radius, fill, bg, outline=None, outline_w=1, glow=None, glow_size=0,
          glow_alpha=T.GLOW_ALPHA):
    """A rounded rectangle of w x h px (glow included) on `bg`, as a Tk image (cached)."""
    key = (w, h, radius, fill, bg, outline, outline_w, glow, glow_size, glow_alpha)
    if key in _cache:
        return _cache[key]
    W, H, g = w * SS, h * SS, glow_size * SS
    r = min(radius * SS, (H - 2 * g) // 2, (W - 2 * g) // 2)
    img = Image.new("RGB", (W, H), T.hex_rgb(bg))
    box = (g, g, W - 1 - g, H - 1 - g)
    if glow and glow_size:
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, r, fill=int(255 * glow_alpha))
        mask = mask.filter(ImageFilter.GaussianBlur(g / 2))
        img.paste(Image.new("RGB", (W, H), T.hex_rgb(glow)), (0, 0), mask)
    d = ImageDraw.Draw(img)
    if outline:
        d.rounded_rectangle(box, r, fill=T.hex_rgb(outline))
        ow = outline_w * SS
        inner = (box[0] + ow, box[1] + ow, box[2] - ow, box[3] - ow)
        d.rounded_rectangle(inner, max(0, r - ow), fill=T.hex_rgb(fill))
    else:
        d.rounded_rectangle(box, r, fill=T.hex_rgb(fill))
    photo = ImageTk.PhotoImage(img.resize((w, h), Image.LANCZOS))
    if len(_cache) > 400:
        _cache.clear()
    _cache[key] = photo
    return photo


# ---------------------------------------------------------------- tooltip
class Tooltip:
    """Shows `text` (a string, or a function returning one; empty = nothing) after the
    pointer rests on the widget for a moment."""

    DELAY_MS = 450

    def __init__(self, widget, text):
        self.widget, self.text, self.tip, self.job = widget, text, None, None
        widget.bind("<Enter>", self.schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def schedule(self, _=None):
        self.cancel()
        self.job = self.widget.after(self.DELAY_MS, self.show)

    def cancel(self):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None

    def show(self):
        text = self.text() if callable(self.text) else self.text
        if not text or self.tip:
            return
        x = self.widget.winfo_rootx() + T.px(4)
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + T.px(6)
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.configure(bg=T.BORDER_HI)
        tk.Label(self.tip, text=text, font=T.font("hint"), bg=T.SURFACE_HI, fg=T.TEXT,
                 justify="left", wraplength=T.px(320), padx=T.px(10), pady=T.px(6)).pack(padx=1, pady=1)
        self.tip.update_idletasks()
        sw = self.widget.winfo_screenwidth()
        x = min(x, sw - self.tip.winfo_width() - T.px(8))
        self.tip.wm_geometry(f"+{x}+{y}")

    def hide(self, _=None):
        self.cancel()
        if self.tip:
            self.tip.destroy()
            self.tip = None


# ---------------------------------------------------------------- card
class Card(tk.Frame):
    """A rounded glass card. Put content into `card.body` (a frame in the card's colour)."""

    def __init__(self, parent, outer=T.BG, fill=T.SURFACE, radius=T.RADIUS_CARD, glow=True,
                 pad=T.CARD_PAD, edge=T.BORDER):
        super().__init__(parent, bg=outer, highlightthickness=0, bd=0)
        self.outer, self.fill, self.radius, self.edge = outer, fill, radius, edge
        self.glow = T.px(T.GLOW_SIZE) if glow else 0
        self.bg_label = tk.Label(self, bd=0, bg=outer)
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
        inset = self.glow + T.px(pad)
        self.body = tk.Frame(self, bg=fill, bd=0, highlightthickness=0)
        self.body.pack(fill="both", expand=True, padx=inset, pady=inset)
        self.job = None
        self.bind("<Configure>", self._resized)

    def _resized(self, _=None):
        if self.job:
            self.after_cancel(self.job)
        self.job = self.after(30, self._draw)

    def _draw(self):
        self.job = None
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        self.image = shape(w, h, T.px(self.radius), self.fill, self.outer, outline=self.edge,
                           glow=T.GLOW if self.glow else None, glow_size=self.glow)
        self.bg_label.config(image=self.image)
        self.bg_label.lower()

    def set_fill(self, fill, edge=None):
        self.fill, self.edge = fill, edge or self.edge
        self.body.config(bg=fill)
        self._draw()


# ---------------------------------------------------------------- pills
KINDS = {  # fill, text, edge, hover fill, pressed fill
    "primary": (T.PINK, T.ON_PINK, None, T.PINK_HI, T.PINK_LO),
    "danger": (None, T.CORAL, T.CORAL, T.mix(T.CORAL, T.BG, 0.14), T.mix(T.CORAL, T.BG, 0.24)),
    "quiet": (T.SURFACE_HI, T.TEXT, T.BORDER_HI, T.mix(T.PINK_SOFT, T.SURFACE_HI, 0.12),
              T.mix(T.PINK_SOFT, T.SURFACE_HI, 0.2)),
    # tabs and filter chips: "selected" is the active one, "ghost" the others
    "selected": (T.SELECTED_FILL, T.PINK_SOFT, T.PINK, T.SELECTED_FILL, T.SELECTED_FILL),
    "ghost": (None, T.MUTED, T.BORDER, T.mix(T.PINK_SOFT, T.BG, 0.08), T.mix(T.PINK_SOFT, T.BG, 0.14)),
}


class PillButton(tk.Label):
    """A pill-shaped button. kind: primary (pink), danger (coral outline), quiet."""

    def __init__(self, parent, text, command, kind="primary", outer=T.BG, font="button",
                 tooltip=None, padx=18, pady=7):
        self.kind, self.outer, self.command = kind, outer, command
        self.fnt = T.font(font)
        self.padx, self.pady = T.px(padx), T.px(pady)
        super().__init__(parent, text=text, compound="center", bd=0, highlightthickness=0,
                         bg=outer, font=self.fnt, cursor="hand2", takefocus=1)
        self.enabled, self.state, self.reason = True, "normal", ""
        self.tip_text = tooltip
        self.tooltip = Tooltip(self, self._tip)
        self.bind("<Enter>", lambda _: self._set("hover"))
        self.bind("<Leave>", lambda _: self._set("normal"))
        self.bind("<ButtonPress-1>", lambda _: self._set("pressed"))
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<KeyPress-space>", lambda _: self.invoke())
        self.bind("<KeyPress-Return>", lambda _: self.invoke())
        self.bind("<FocusIn>", lambda _: self._draw())
        self.bind("<FocusOut>", lambda _: self._draw())
        self._draw()

    def _tip(self):
        if not self.enabled and self.reason:
            return self.reason
        return self.tip_text() if callable(self.tip_text) else self.tip_text

    def _release(self, event):
        inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        self._set("hover" if inside else "normal")
        if inside:
            self.invoke()

    def invoke(self):
        if self.enabled and self.command:
            self.command()

    def _set(self, state):
        self.state = state
        self._draw()

    def set_kind(self, kind):
        self.kind = kind
        self._draw()

    def set_text(self, text):
        self.config(text=text)
        self._draw()

    def set_enabled(self, on, reason=""):
        """Off: drawn greyed (still readable), no hand cursor; the tooltip says `reason`."""
        self.enabled, self.reason = on, "" if on else reason
        self.config(cursor="hand2" if on else "arrow", takefocus=1 if on else 0)
        self._draw()

    def _draw(self):
        fill, fg, edge, hover, pressed = KINDS[self.kind]
        if not self.enabled:
            fill, fg, edge = T.SURFACE_HI if self.kind == "primary" else None, T.DISABLED, T.BORDER
        elif self.state == "hover":
            fill = hover
        elif self.state == "pressed":
            fill = pressed
        focused = self.enabled and self.focus_displayof() == self
        w = self.fnt.measure(self["text"]) + 2 * self.padx
        h = self.fnt.metrics("linespace") + 2 * self.pady
        self.image = shape(w, h, h // 2, fill or self.outer, self.outer,
                           outline=T.PINK if focused else edge, outline_w=2 if focused else 1)
        self.config(image=self.image, fg=fg, width=w, height=h)


class Badge(tk.Label):
    """A pill-shaped label: set(text, fill, fg[, edge])."""

    def __init__(self, parent, outer=T.BG, font="button", padx=14, pady=5):
        super().__init__(parent, compound="center", bd=0, bg=outer, font=T.font(font))
        self.outer, self.fnt = outer, T.font(font)
        self.padx, self.pady = T.px(padx), T.px(pady)

    def set(self, text, fill, fg, edge=None):
        w = self.fnt.measure(text) + 2 * self.padx
        h = self.fnt.metrics("linespace") + 2 * self.pady
        self.image = shape(w, h, h // 2, fill, self.outer, outline=edge)
        self.config(text=text, image=self.image, fg=fg, width=w, height=h)


# ---------------------------------------------------------------- motion
def pop(label, colour=T.PINK_SOFT, rest=T.TEXT):
    """A short pop for a number that went up: it flashes soft pink and grows a little,
    then settles (about ANIM_MS). With reduced motion: no animation."""
    if T.reduced_motion():
        return
    f = label.cget("font")
    base = T.font("value")
    size = base.cget("size")
    big = (base.cget("family"), size + 3, base.cget("weight"))
    steps = max(1, T.ANIM_MS // T.ANIM_STEP_MS)

    def frame(i):
        if not label.winfo_exists():
            return
        if i == 0:
            label.config(fg=colour, font=big)
        if i == steps // 2:
            label.config(font=f)
        if i >= steps:
            label.config(fg=rest, font=f)
            return
        label.after(T.ANIM_STEP_MS, frame, i + 1)

    frame(0)


# ---------------------------------------------------------------- text field
class Field(tk.Frame):
    """A rounded text field with a placeholder (shown in a hint colour while it's empty).
    on_change(text) is called on every edit; Esc clears it."""

    def __init__(self, parent, placeholder="", width=22, outer=T.BG, on_change=None, font="body"):
        super().__init__(parent, bg=outer)
        self.outer, self.placeholder, self.on_change = outer, placeholder, on_change
        self.bg_label = tk.Label(self, bd=0, bg=outer)
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
        self.var = tk.StringVar()
        self.entry = tk.Entry(self, textvariable=self.var, width=width, font=T.font(font), bd=0,
                              relief="flat", highlightthickness=0, bg=T.SURFACE_HI, fg=T.TEXT,
                              insertbackground=T.TEXT, selectbackground=T.SELECT,
                              selectforeground=T.TEXT, disabledbackground=T.SURFACE_HI)
        self.entry.pack(padx=T.px(12), pady=T.px(6))
        self.showing_placeholder = False
        self.entry.bind("<FocusIn>", self._focus_in)
        self.entry.bind("<FocusOut>", self._focus_out)
        self.entry.bind("<Escape>", lambda _: self.clear())
        self.var.trace_add("write", self._changed)
        self.bind("<Configure>", lambda _: self._draw())
        self._focus_out()

    def _draw(self, focused=False):
        w, h = self.winfo_width(), self.winfo_height()
        if w > 4 and h > 4:
            self.image = shape(w, h, T.px(T.RADIUS_INPUT), T.SURFACE_HI, self.outer,
                               outline=T.PINK if focused else T.BORDER_HI, outline_w=2 if focused else 1)
            self.bg_label.config(image=self.image)
            self.bg_label.lower()

    def _focus_in(self, _=None):
        if self.showing_placeholder:
            self.showing_placeholder = False
            self.entry.config(fg=T.TEXT)
            self.var.set("")
        self._draw(True)

    def _focus_out(self, _=None):
        if not self.var.get():
            self.showing_placeholder = True
            self.entry.config(fg=T.FAINT)
            self.var.set(self.placeholder)
        self._draw(False)

    def _changed(self, *_):
        if self.on_change and not self.showing_placeholder:
            self.on_change(self.get())

    def get(self):
        return "" if self.showing_placeholder else self.var.get()

    def set(self, text):
        self._focus_in()
        self.var.set(text)
        if self.focus_get() is not self.entry:
            self._focus_out()

    def clear(self):
        if self.get():
            self.var.set("")
        self.winfo_toplevel().focus_set()
        return "break"

    def focus(self):
        self.entry.focus_set()
        self.entry.select_range(0, "end")


# ---------------------------------------------------------------- switches
def _track(on, enabled, focused, outer):
    """The image of a toggle switch: a pill track with a round knob."""
    w, h = T.px(38), T.px(22)
    key = ("track", on, enabled, focused, outer, w, h)
    if key in _cache:
        return _cache[key]
    W, H = w * SS, h * SS
    img = Image.new("RGB", (W, H), T.hex_rgb(outer))
    d = ImageDraw.Draw(img)
    if on:
        track, edge, knob = (T.PINK, T.PINK, T.ON_PINK) if enabled else (T.SURFACE_HI, T.BORDER, T.DISABLED)
    else:
        track, edge, knob = T.SURFACE_HI, (T.BORDER_HI if enabled else T.BORDER), (T.MUTED if enabled else T.DISABLED)
    if focused:
        edge = T.PINK_SOFT
    d.rounded_rectangle((0, 0, W - 1, H - 1), H // 2, fill=T.hex_rgb(edge))
    b = SS * (2 if focused else 1)
    d.rounded_rectangle((b, b, W - 1 - b, H - 1 - b), H // 2 - b, fill=T.hex_rgb(track))
    r = H // 2 - 3 * SS
    cx = W - H // 2 if on else H // 2
    d.ellipse((cx - r, H // 2 - r, cx + r, H // 2 + r), fill=T.hex_rgb(knob))
    photo = ImageTk.PhotoImage(img.resize((w, h), Image.LANCZOS))
    _cache[key] = photo
    return photo


class Toggle(tk.Label):
    """An on/off switch with its label: click, Space or Enter flips it. command(on) is called
    after a change. set_enabled(False, reason) greys it out; the tooltip then says why."""

    def __init__(self, parent, text, command=None, on=False, outer=T.BG, tooltip=None, font="body"):
        super().__init__(parent, text="  " + text, compound="left", bd=0, bg=outer, font=T.font(font),
                         cursor="hand2", takefocus=1, highlightthickness=0, padx=T.px(4))
        self.outer, self.command, self.on, self.enabled, self.reason = outer, command, on, True, ""
        self.tip_text = tooltip
        Tooltip(self, lambda: self.reason if not self.enabled and self.reason else
                (self.tip_text() if callable(self.tip_text) else self.tip_text))
        self.bind("<Button-1>", lambda _: self.flip())
        self.bind("<KeyPress-space>", lambda _: self.flip())
        self.bind("<KeyPress-Return>", lambda _: self.flip())
        self.bind("<FocusIn>", lambda _: self._draw())
        self.bind("<FocusOut>", lambda _: self._draw())
        self._draw()

    def flip(self):
        if self.enabled:
            self.set(not self.on)
            if self.command:
                self.command(self.on)

    def set(self, on):
        self.on = bool(on)
        self._draw()

    def set_enabled(self, on, reason=""):
        self.enabled, self.reason = on, "" if on else reason
        self.config(cursor="hand2" if on else "arrow", takefocus=1 if on else 0)
        self._draw()

    def _draw(self):
        focused = self.enabled and self.focus_displayof() == self
        self.image = _track(self.on, self.enabled, focused, self.outer)
        self.config(image=self.image, fg=(T.TEXT if self.on else T.MUTED) if self.enabled else T.DISABLED)


class Segmented(tk.Frame):
    """Pick one of a few options, all visible: [ Automatic | Cursor ]. command(value) is called
    after a change."""

    def __init__(self, parent, options, value, command=None, outer=T.BG, tooltip=None, font="hint"):
        super().__init__(parent, bg=outer)
        self.command, self.value, self.enabled, self.reason = command, value, True, ""
        self.buttons = {}
        for i, opt in enumerate(options):
            b = PillButton(self, opt, lambda o=opt: self.pick(o), kind="ghost", outer=outer, font=font,
                           padx=12, pady=4, tooltip=tooltip)
            b.pack(side="left", padx=(0 if i == 0 else T.px(3), 0))
            self.buttons[opt] = b
        self.set(value)

    def pick(self, value):
        if self.enabled and value != self.value:
            self.set(value)
            if self.command:
                self.command(value)

    def set(self, value):
        self.value = value
        for opt, b in self.buttons.items():
            b.set_kind("selected" if opt == value else "ghost")

    def set_enabled(self, on, reason=""):
        self.enabled = on
        for opt, b in self.buttons.items():
            # the chosen option stays readable (it is what will be used); the other one is off
            b.set_enabled(on or opt == self.value, reason)
            if not on and opt == self.value:
                b.reason = reason
                b.config(cursor="arrow")


# ---------------------------------------------------------------- banner
class Banner(Card):
    """A rounded notice in a meaning colour: icon, bold title, a line of help, and optional
    action links [(text, function)]. show(...) / hide()."""

    def __init__(self, parent, outer=T.BG):
        super().__init__(parent, outer=outer, fill=T.SURFACE, glow=False, pad=10)
        self.outer = outer
        row = tk.Frame(self.body, bg=T.SURFACE)
        row.pack(fill="x")
        self.icon = tk.Label(row, font=T.font("head"), bg=T.SURFACE)
        self.icon.pack(side="left", anchor="n", padx=(0, T.px(10)))
        col = tk.Frame(row, bg=T.SURFACE)
        col.pack(side="left", fill="x", expand=True)
        self.title = tk.Label(col, font=T.font("button"), bg=T.SURFACE, anchor="w", justify="left")
        self.title.pack(fill="x")
        self.text = tk.Label(col, font=T.font("hint"), bg=T.SURFACE, fg=T.TEXT, anchor="w", justify="left")
        self.text.pack(fill="x")
        self.actions = tk.Frame(col, bg=T.SURFACE)
        self.actions.pack(fill="x")
        self.parts = [self.body, row, self.icon, col, self.title, self.text, self.actions]
        self.bind("<Configure>", self._wrap, add="+")

    def _wrap(self, _=None):
        w = self.winfo_width() - T.px(90)
        if w > 100:
            self.title.config(wraplength=w)
            self.text.config(wraplength=w)

    def show(self, colour, icon, title, text="", actions=()):
        fill = T.mix(colour, T.SURFACE, 0.12)
        for w in self.parts:
            w.config(bg=fill)
        self.set_fill(fill, edge=T.mix(colour, T.SURFACE, 0.7))
        self.icon.config(text=icon, fg=colour)
        self.title.config(text=title, fg=colour)
        self.text.config(text=text)
        self.text.pack_configure() if text else self.text.pack_forget()
        for child in self.actions.winfo_children():
            child.destroy()
        for i, (label, fn) in enumerate(actions):
            a = tk.Label(self.actions, text=label + "  ›", font=T.font("hint"), bg=fill, fg=T.PINK_SOFT,
                         cursor="hand2")
            a.pack(side="left", padx=(0, T.px(14)), pady=(T.px(4), 0))
            a.bind("<Button-1>", lambda _, f=fn: f())
        if text and not self.text.winfo_ismapped():
            self.text.pack(fill="x", before=self.actions)
        self._wrap()
