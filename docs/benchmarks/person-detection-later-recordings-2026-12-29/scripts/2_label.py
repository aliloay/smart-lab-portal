"""Draw a box around every person. Saves after every change; the detections of the program are never shown (PROTOCOL.md).

Drag = new box | click = choose a box | Del = remove it | H = partly hidden | S = not sure | Z = undo the last box
Enter or Right = picture is done, next | Left = back | N = nobody in this picture, next
Mouse wheel = zoom | hold the right button and move = shift the zoomed picture
"""
import json
import os
import sys
import time
import tkinter as tk

from PIL import Image, ImageTk

T = os.environ.get('LABEL_DIR') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COL = {'normal': '#00e676', 'hidden': '#ffb300', 'unsure': '#ff5252'}


class App:
    def __init__(self, root):
        self.root, self.order = root, json.load(open(os.path.join(T, 'order.json')))
        root.title('Smart Lab - draw a box around every person')
        root.configure(bg='#111')
        try:
            root.state('zoomed')
        except tk.TclError:
            pass
        self.head = tk.Label(root, font=('Segoe UI', 13, 'bold'), fg='white', bg='#111', anchor='w', padx=10)
        self.head.pack(fill='x')
        tk.Label(root, font=('Segoe UI', 10), fg='#ccc', bg='#111', anchor='w', padx=10, justify='left',
                 text='DRAG = box around the visible part of a person     ENTER = done, next     N = nobody here     LEFT = back\n'
                      'CLICK a box, then:  H = partly hidden   S = not sure it is a person   DEL = remove     Z = undo     WHEEL = zoom').pack(fill='x')
        self.c = tk.Canvas(root, bg='#222', highlightthickness=0, cursor='crosshair')
        self.c.pack(fill='both', expand=True)
        self.boxes, self.sel, self.drag, self.pan, self.zoom, self.off = [], None, None, None, 1.0, [0.0, 0.0]
        self.img, self.shown, self.t0 = None, None, time.time()
        c = self.c
        c.bind('<ButtonPress-1>', self.down); c.bind('<B1-Motion>', self.move); c.bind('<ButtonRelease-1>', self.up)
        c.bind('<ButtonPress-3>', lambda e: setattr(self, 'pan', (e.x, e.y, *self.off))); c.bind('<B3-Motion>', self.panning)
        c.bind('<MouseWheel>', self.wheel); c.bind('<Configure>', lambda e: self.draw(True))
        for k, f in (('<Return>', self.done), ('<Right>', self.done), ('<Left>', self.back), ('<Delete>', self.remove),
                     ('<BackSpace>', self.remove), ('n', self.nobody), ('h', lambda: self.flag('hidden')),
                     ('s', lambda: self.flag('unsure')), ('z', self.undo)):
            root.bind(k, lambda e, f=f: f())
            if len(k) == 1:
                root.bind(k.upper(), lambda e, f=f: f())
        todo = [i for i, n in enumerate(self.order) if not self.read(n).get('done')]
        self.i = todo[0] if todo else 0
        self.load()

    # ---------------------------------------------------------------- files
    def path(self, n):
        return os.path.join(T, 'labels', n + '.json')

    def read(self, n):
        try:
            return json.load(open(self.path(n)))
        except (OSError, ValueError):
            return {}

    def save(self, done=None):
        n = self.order[self.i]
        old = self.read(n)
        d = {'picture': n, 'width': self.img.width, 'height': self.img.height,
             'done': old.get('done', False) if done is None else done,
             'seconds': round(old.get('seconds', 0) + time.time() - self.t0, 1), 'saved': time.strftime('%Y-%m-%d %H:%M:%S'),
             'boxes': [{'xywh': [round(v, 1) for v in b['xywh']], 'kind': b['kind']} for b in self.boxes]}
        self.t0 = time.time()
        with open(self.path(n) + '.tmp', 'w') as f:
            json.dump(d, f)
        os.replace(self.path(n) + '.tmp', self.path(n))

    def load(self):
        n = self.order[self.i]
        self.img = Image.open(os.path.join(T, 'frames', n + '.png')).convert('RGB')
        self.boxes, self.sel, self.zoom, self.off, self.t0 = self.read(n).get('boxes', []), None, 1.0, [0.0, 0.0], time.time()
        self.draw(True)

    # ---------------------------------------------------------------- view
    def scale(self):
        w, h = max(self.c.winfo_width(), 50), max(self.c.winfo_height(), 50)
        return min(w / self.img.width, h / self.img.height) * self.zoom

    def to_img(self, x, y):
        s = self.scale()
        return min(max(x / s + self.off[0], 0), self.img.width), min(max(y / s + self.off[1], 0), self.img.height)

    def draw(self, picture=False):
        if self.img is None:
            return
        s, (ox, oy) = self.scale(), self.off
        w, h = max(self.c.winfo_width(), 50), max(self.c.winfo_height(), 50)
        if picture or self.shown is None:
            x2, y2 = min(self.img.width, ox + w / s), min(self.img.height, oy + h / s)
            part = self.img.crop((int(ox), int(oy), int(x2), int(y2)))
            self.shown = ImageTk.PhotoImage(part.resize((max(1, int(part.width * s)), max(1, int(part.height * s))), Image.BILINEAR))
        self.c.delete('all')
        self.c.create_image(0, 0, image=self.shown, anchor='nw')
        for k, b in enumerate(self.boxes):
            x, y, bw, bh = b['xywh']
            p = ((x - ox) * s, (y - oy) * s, (x + bw - ox) * s, (y + bh - oy) * s)
            self.c.create_rectangle(*p, outline=COL[b['kind']], width=4 if k == self.sel else 2)
            if b['kind'] != 'normal':
                self.c.create_text(p[0] + 4, p[1] + 2, anchor='nw', fill=COL[b['kind']], font=('Segoe UI', 10, 'bold'),
                                   text={'hidden': 'partly hidden', 'unsure': 'not sure'}[b['kind']])
        n = sum(bool(self.read(o).get('done')) for o in self.order)
        self.head.config(text=f'Picture {self.i + 1} of {len(self.order)}      boxes here: {len(self.boxes)}      finished: {n} of {len(self.order)}'
                              + ('      THIS PICTURE IS DONE' if self.read(self.order[self.i]).get('done') else ''))

    # ---------------------------------------------------------------- mouse
    def down(self, e):
        self.drag = (*self.to_img(e.x, e.y), e.x, e.y)

    def move(self, e):
        if self.drag:
            self.c.delete('new')
            self.c.create_rectangle(self.drag[2], self.drag[3], e.x, e.y, outline='white', width=2, tags='new')

    def up(self, e):
        if not self.drag:
            return
        x0, y0, sx, sy = self.drag
        self.drag = None
        x1, y1 = self.to_img(e.x, e.y)
        if abs(e.x - sx) < 6 or abs(e.y - sy) < 6:                       # a click: choose the smallest box under it
            hit = [(b['xywh'][2] * b['xywh'][3], k) for k, b in enumerate(self.boxes)
                   if b['xywh'][0] <= x1 <= b['xywh'][0] + b['xywh'][2] and b['xywh'][1] <= y1 <= b['xywh'][1] + b['xywh'][3]]
            self.sel = min(hit)[1] if hit else None
        else:
            self.boxes.append({'xywh': [min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)], 'kind': 'normal'})
            self.sel = len(self.boxes) - 1
            self.save(False)
        self.draw()

    def wheel(self, e):
        x, y = self.to_img(e.x, e.y)
        self.zoom = min(6.0, max(1.0, self.zoom * (1.25 if e.delta > 0 else 0.8)))
        s = self.scale()
        self.off = [x - e.x / s, y - e.y / s]
        self.clip()

    def panning(self, e):
        if self.pan:
            s = self.scale()
            self.off = [self.pan[2] - (e.x - self.pan[0]) / s, self.pan[3] - (e.y - self.pan[1]) / s]
            self.clip()

    def clip(self):
        s = self.scale()
        self.off = [min(max(self.off[0], 0), max(0, self.img.width - self.c.winfo_width() / s)),
                    min(max(self.off[1], 0), max(0, self.img.height - self.c.winfo_height() / s))]
        self.draw(True)

    # ---------------------------------------------------------------- keys
    def flag(self, kind):
        if self.sel is not None:
            b = self.boxes[self.sel]
            b['kind'] = 'normal' if b['kind'] == kind else kind
            self.save(); self.draw()

    def remove(self):
        if self.sel is not None:
            self.boxes.pop(self.sel); self.sel = None
            self.save(False); self.draw()

    def undo(self):
        if self.boxes:
            self.boxes.pop(); self.sel = None
            self.save(False); self.draw()

    def done(self):
        if not self.boxes:
            self.head.config(text='No box drawn. If nobody is in this picture, press N.')
            return
        self.save(True); self.step(1)

    def nobody(self):
        if self.boxes:
            self.head.config(text='There are boxes in this picture. Remove them first (Z), then press N.')
            return
        self.save(True); self.step(1)

    def back(self):
        self.step(-1)

    def step(self, d):
        j = self.i + d
        if j >= len(self.order):
            left = [k for k, n in enumerate(self.order) if not self.read(n).get('done')]
            if not left:
                self.draw()
                self.head.config(text='ALL PICTURES ARE DONE. Thank you. Close this window.')
                return
            j = left[0]
        self.i = max(0, j)
        self.load()


if __name__ == '__main__':
    r = tk.Tk()
    App(r)
    r.mainloop()
