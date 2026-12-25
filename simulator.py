"""Lumen · hardware-free preview of the same cabinet and K580PRO frame generators."""
# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import ttk

# The source tree and the self-contained zipapp share the same rendering code.
if not getattr(globals().get('__loader__'), 'archive', None):
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'Aplicativo'))

from slstudio import geometry, partituras, vata_cenas, vata_mapa

BG, PANEL, TEXT, MUTED, ACCENT = '#090e19', '#121c30', '#f4f7ff', '#a8bed5', '#71eed2'
LABELS = {
    'en': ('Lighting lab', 'Simulated data  /  No hardware access', 'Effect', 'Brightness',
           'Pause', 'Resume', 'Frame', 'Load', 'Temperature', 'Select a light to see its RGB value'),
    'pt': ('Laboratório de luz', 'Dados simulados  /  Sem acesso aos dispositivos', 'Efeito', 'Brilho',
           'Pausar', 'Continuar', 'Quadro', 'Uso', 'Temperatura', 'Selecione um LED para ver a cor RGB'),
}


def hex_color(pixel):
    return '#' + bytes(pixel).hex()


class Lab:
    def __init__(self, root, lang):
        self.root, self.words = root, LABELS[lang]
        root.title('Lumen  ·  ' + self.words[0])
        root.configure(bg=BG)
        root.resizable(False, False)
        self.time = 0.0
        self.last = time.monotonic()
        self.paused = False
        self.selected = None
        self.brightness = tk.IntVar(value=80)
        self.metric = tk.StringVar(value=self.words[9])
        self.pixel_ids, self.pixel_names, self.fills = [], [], []
        self.description = tk.StringVar(value=self.words[10])
        self.label('L U M E N     /     ' + self.words[0], 16, TEXT).pack(anchor='w', padx=22, pady=(16, 2))
        self.label(self.words[1], 10, ACCENT).pack(anchor='w', padx=22)
        controls = tk.Frame(root, bg=BG)
        controls.pack(fill='x', padx=22, pady=(14, 8))
        self.label(self.words[2], 10, MUTED, controls).pack(side='left')
        self.effect = ttk.Combobox(controls, width=19, values=partituras.NAMES, state='readonly')
        self.effect.current(partituras.NAMES.index('Prisma'))
        self.effect.pack(side='left', padx=(6, 18))
        self.label(self.words[3], 10, MUTED, controls).pack(side='left')
        ttk.Scale(controls, from_=0, to=100, length=106, variable=self.brightness).pack(side='left', padx=8)
        ttk.Combobox(controls, width=13, textvariable=self.metric, values=self.words[8:10],
                     state='readonly').pack(side='left', padx=8)
        self.toggle = ttk.Button(controls, text=self.words[4], command=self.pause)
        self.toggle.pack(side='right')
        self.canvas = c = tk.Canvas(root, width=770, height=478, bg=BG, highlightthickness=0)
        c.pack(padx=16)
        c.create_rectangle(10, 4, 760, 249, fill=PANEL, outline='')
        c.create_oval(231, 15, 443, 227, fill='#090f1f', outline='#2f425e', width=2)
        c.create_oval(258, 42, 416, 200, fill='#121c31', outline='#314769', width=3)
        self.gauge = c.create_arc(258, 42, 416, 200, start=225, style='arc', outline=ACCENT, width=5)
        c.create_text(337, 83, text='C P U', fill=MUTED, font=('Segoe UI', 11, 'bold'))
        self.screen = c.create_text(337, 124, fill=TEXT, font=('Segoe UI', 25, 'bold'))
        self.caption = c.create_text(337, 163, fill=ACCENT, font=('Segoe UI', 10))
        c.create_text(90, 87, text='SL  /  40', fill=TEXT, font=('Segoe UI', 12, 'bold'))
        c.create_text(90, 115, text='12 + 8   ×   2', fill=MUTED, font=('Segoe UI', 10))
        c.create_text(90, 145, text='RGB  /  20', fill=TEXT, font=('Segoe UI', 11, 'bold'))
        c.create_text(673, 108, text='RAM', fill=TEXT, font=('Segoe UI', 12, 'bold'))
        c.create_text(673, 135, text='12   ×   2', fill=MUTED, font=('Segoe UI', 10))
        for i, (x, y, w, h) in enumerate(geometry.RECTS):
            self.led(200 + x * 1.59, 15 + y * .88, w * 1.38, h * .78, f'SL {i + 1:02}')
        for i in range(24):
            self.led(540 + i // 12 * 34, 15 + i % 12 * 17.7, 23, 15, f'RAM {1 + i // 12} / {i % 12 + 1}')
        for i in range(20):
            self.led(16 + i * 37.2, 231, 34, 10, f'RGB {i + 1:02}')
        for key in vata_mapa.KEYS:
            x, y = 16 + key.x * 8.2, 266 + key.y * 8.2
            w, h = key.w * 8.2 - 3, key.h * 8.2 - 3
            self.led(x, y, w, h, 'K580PRO / ' + key.title)
            c.create_text(x + w / 2, y + h / 2, text=key.title, fill=TEXT, font=('Segoe UI', 8),
                          tags=('pixel' + str(len(self.pixel_ids) - 1),))
        self.status = tk.Label(root, textvariable=self.description, bg=BG, fg=MUTED,
                               font=('Consolas', 10), anchor='w')
        self.status.pack(fill='x', padx=24, pady=(1, 15))
        self.tick()

    def label(self, text, size, color, parent=None):
        return tk.Label(parent or self.root, text=text, bg=BG, fg=color, font=('Segoe UI', size))

    def led(self, x, y, w, h, name):
        i = len(self.pixel_ids)
        tag = 'pixel' + str(i)
        item = self.canvas.create_rectangle(x, y, x + w, y + h, outline='#304264',
                                            fill=BG, tags=(tag,))
        self.pixel_ids.append(item)
        self.pixel_names.append(name)
        self.fills.append(None)
        self.canvas.tag_bind(tag, '<Button-1>', lambda event, index=i: self.select(index))

    def select(self, index):
        if self.selected is not None:
            self.canvas.itemconfigure(self.pixel_ids[self.selected], outline='#304264', width=1)
        self.selected = index
        self.canvas.itemconfigure(self.pixel_ids[index], outline='white', width=2)

    def pause(self):
        self.paused = not self.paused
        self.toggle.configure(text=self.words[5 if self.paused else 4])

    def tick(self):
        now = time.monotonic()
        if not self.paused:
            self.time += min(.1, now - self.last)
        self.last = now
        effect = partituras.FIRST + self.effect.current()
        brightness = max(0, min(100, int(self.brightness.get())))
        colors = partituras.defaults(effect)
        case = partituras.frame(effect, colors, self.time, brightness)
        scene = vata_cenas.scene('fx' + str(effect), brightness, colors)
        keys = vata_cenas.rendered(scene, self.time)
        data = case + keys
        for i, item in enumerate(self.pixel_ids):
            pixel = data[3*i:3*i+3]
            if self.fills[i] == pixel:
                continue
            self.fills[i] = pixel
            fill = pixel if i < 84 else bytes(8 + v * 52 // 100 for v in pixel)
            self.canvas.itemconfigure(item, fill=hex_color(fill))
        if self.selected is not None:
            i = self.selected
            self.description.set(f'{self.pixel_names[i]}    {hex_color(self.fills[i]).upper()}'
                                 f'     {self.words[6]}  {int(self.time * partituras.HZ)}')
        temp = self.metric.get() == self.words[9]
        value = round(53 + 9 * math.sin(.65 * self.time) if temp else 47 + 36 * math.sin(self.time))
        self.canvas.itemconfigure(self.gauge, extent=-2.7 * value)
        self.canvas.itemconfigure(self.screen, text=f'{value}°C' if temp else f'{value}%')
        self.canvas.itemconfigure(self.caption, text=self.metric.get())
        self.root.after(120 if self.paused or not self.root.winfo_viewable() else 33, self.tick)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lang', choices=LABELS, default='en')
    args = parser.parse_args()
    window = tk.Tk()
    Lab(window, args.lang)
    window.mainloop()


if __name__ == '__main__':
    main()
