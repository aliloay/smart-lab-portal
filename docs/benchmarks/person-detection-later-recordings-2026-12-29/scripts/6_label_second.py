"""Second drawing of the boxes (PROTOCOL.md, "Second pass"). Same tool as 2_label.py, other folder and other order.
New: the edges of the chosen box can be pulled with the mouse. The first boxes and the detections are never shown."""
import importlib.util
import json
import os
import time
import tkinter as tk

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sp = importlib.util.spec_from_file_location('label', os.path.join(HERE, '2_label.py'))
L = importlib.util.module_from_spec(sp)
sp.loader.exec_module(L)
L.T = os.environ.get('LABEL_DIR') or os.path.join(BASE, 'second_pass')
FRAMES = os.environ.get('FRAMES_DIR') or os.path.join(BASE, 'frames')
NEAR = 9


class App(L.App):
    edge = None

    def __init__(self, root):
        super().__init__(root)
        root.title('Smart Lab - second pass: careful boxes')
        for w in root.winfo_children():
            if isinstance(w, tk.Label) and w is not self.head:
                w.config(text='CAREFUL BOXES: all four edges touch the person (head, hands, feet, as far as visible). No chair, no bag.     DRAG = new box     PULL AN EDGE of the thick box = move it\n'
                              'CLICK a box, then:  H = partly hidden   S = not sure   DEL = remove     Z = undo     WHEEL = zoom, RIGHT BUTTON = shift     ENTER = done, next     N = nobody     LEFT = back')

    def load(self):
        n = self.order[self.i]
        self.img = Image.open(os.path.join(FRAMES, n + '.png')).convert('RGB')
        self.boxes, self.sel, self.zoom, self.off, self.t0 = self.read(n).get('boxes', []), None, 1.0, [0.0, 0.0], time.time()
        self.draw(True)

    def down(self, e):
        self.edge = None
        if self.sel is not None:
            s, (ox, oy) = self.scale(), self.off
            x, y, w, h = self.boxes[self.sel]['xywh']
            x0, y0, x1, y1 = (x - ox) * s, (y - oy) * s, (x + w - ox) * s, (y + h - oy) * s
            inx, iny = x0 - NEAR <= e.x <= x1 + NEAR, y0 - NEAR <= e.y <= y1 + NEAR
            hx = [k for k, v in (('l', x0), ('r', x1)) if abs(e.x - v) <= NEAR and iny]
            hy = [k for k, v in (('t', y0), ('b', y1)) if abs(e.y - v) <= NEAR and inx]
            if hx or hy:
                self.edge = (hx[:1] + hy[:1])
                return
        super().down(e)

    def move(self, e):
        if not self.edge:
            return super().move(e)
        px, py = self.to_img(e.x, e.y)
        b = self.boxes[self.sel]
        x, y, w, h = b['xywh']
        x1, y1 = x + w, y + h
        if 'l' in self.edge: x = min(px, x1 - 4)
        if 'r' in self.edge: x1 = max(px, x + 4)
        if 't' in self.edge: y = min(py, y1 - 4)
        if 'b' in self.edge: y1 = max(py, y + 4)
        b['xywh'] = [x, y, x1 - x, y1 - y]
        self.draw()

    def up(self, e):
        if not self.edge:
            return super().up(e)
        self.edge = None
        self.save(False)
        self.draw()


if __name__ == '__main__':
    r = tk.Tk()
    App(r)
    r.mainloop()
