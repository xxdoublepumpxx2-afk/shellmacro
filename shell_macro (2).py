import time
import threading
import tkinter as tk
from tkinter import ttk
import keyboard
import numpy as np
import cv2
from PIL import ImageGrab
import pyautogui

# ─── State ────────────────────────────────────────────────────────────────────
running = False
quit_flag = False
region = None  # (x, y, w, h)
last_hit = "---"
last_red = 0
last_surge = 0
status_text = "IDLE"

# ─── HSV Color Detection ──────────────────────────────────────────────────────
def scan(region):
    x, y, w, h = region
    img = ImageGrab.grab(bbox=(x, y, x+w, y+h))
    frame = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    surge_x = int(w * 0.80)
    ring_area = hsv[:, :surge_x]
    surge_area = hsv[:, surge_x:]

    # Red bar (wraps in HSV — need two ranges)
    red_lo1 = cv2.inRange(ring_area, (0,   100, 80),  (10,  255, 255))
    red_lo2 = cv2.inRange(ring_area, (168, 100, 80),  (180, 255, 255))
    red_mask = cv2.bitwise_or(red_lo1, red_lo2)

    # White perfect zone
    white_mask = cv2.inRange(ring_area, (0, 0, 230), (180, 30, 255))

    # Gray nice zone
    gray_mask = cv2.inRange(ring_area, (0, 0, 100), (180, 40, 220))

    # Green flash (post-click animation)
    green_mask = cv2.inRange(ring_area, (35, 80, 150), (75, 255, 255))

    # Teal surge bar
    surge_mask = cv2.inRange(surge_area, (85, 100, 80), (100, 255, 255))

    red_px    = cv2.countNonZero(red_mask)
    white_px  = cv2.countNonZero(white_mask)
    gray_px   = cv2.countNonZero(gray_mask)
    green_px  = cv2.countNonZero(green_mask)
    surge_px  = cv2.countNonZero(surge_mask)

    anim_playing  = green_px  > 200
    surge_warning = surge_px  > 300
    perfect_hit   = red_px > 5 and white_px > 20
    nice_hit      = red_px > 5 and gray_px  > 30 and not perfect_hit

    return {
        "red": red_px, "white": white_px, "gray": gray_px,
        "surge": surge_px, "anim": anim_playing,
        "surge_warn": surge_warning,
        "perfect": perfect_hit, "nice": nice_hit
    }

def do_click(region):
    cx = region[0] + region[2] // 2
    cy = region[1] + region[3] // 2
    pyautogui.click(cx, cy)

# ─── Macro Loop ───────────────────────────────────────────────────────────────
def macro_loop():
    global running, quit_flag, last_hit, last_red, last_surge, status_text
    while not quit_flag:
        if not running or region is None:
            status_text = "IDLE"
            time.sleep(0.1)
            continue
        try:
            r = scan(region)
            last_red   = r["red"]
            last_surge = r["surge"]

            if r["anim"]:
                status_text = "WAITING"
                time.sleep(0.4)
                continue

            if r["perfect"]:
                status_text = "RUNNING"
                last_hit = "PERFECT!"
                do_click(region)
                time.sleep(0.15)
            elif r["nice"]:
                status_text = "RUNNING"
                last_hit = "NICE!"
                do_click(region)
                time.sleep(0.15)
            else:
                status_text = "RUNNING"
                time.sleep(0.016)
        except Exception as e:
            time.sleep(0.1)

# ─── Area Selector ────────────────────────────────────────────────────────────
def select_area():
    global region
    result = {}

    sel = tk.Toplevel()
    sel.attributes("-fullscreen", True)
    sel.attributes("-alpha", 0.35)
    sel.attributes("-topmost", True)
    sel.configure(bg="black")
    sel.config(cursor="crosshair")

    canvas = tk.Canvas(sel, bg="black", highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    label = tk.Label(sel, text="Drag a box around the RING, then release",
                     fg="white", bg="black", font=("Arial", 22, "bold"))
    label.place(relx=0.5, rely=0.04, anchor="center")

    start = {}
    rect_id = [None]

    def on_press(e):
        start["x"], start["y"] = e.x, e.y

    def on_drag(e):
        if rect_id[0]:
            canvas.delete(rect_id[0])
        rect_id[0] = canvas.create_rectangle(
            start["x"], start["y"], e.x, e.y,
            outline="#ff3232", width=2)

    def on_release(e):
        x1, y1 = min(start["x"], e.x), min(start["y"], e.y)
        x2, y2 = max(start["x"], e.x), max(start["y"], e.y)
        result["region"] = (x1, y1, x2 - x1, y2 - y1)
        sel.destroy()

    canvas.bind("<ButtonPress-1>",   on_press)
    canvas.bind("<B1-Motion>",       on_drag)
    canvas.bind("<ButtonRelease-1>", on_release)
    sel.wait_window()

    if "region" in result:
        region = result["region"]
        return True
    return False

# ─── GUI ──────────────────────────────────────────────────────────────────────
class App:
    def __init__(self, root):
        self.root = root
        root.title("Shell Macro v1.0")
        root.resizable(False, False)
        root.attributes("-topmost", True)
        root.configure(bg="#1a1a2e")

        pad = {"padx": 14, "pady": 6}

        tk.Label(root, text="Shell Macro v1.0", font=("Arial", 16, "bold"),
                 bg="#1a1a2e", fg="#e94560").pack(pady=(16, 4))

        self.region_lbl = tk.Label(root, text="No region selected",
                                   font=("Arial", 10), bg="#1a1a2e", fg="#aaaaaa")
        self.region_lbl.pack()

        btn_frame = tk.Frame(root, bg="#1a1a2e")
        btn_frame.pack(pady=10)

        self.sel_btn = tk.Button(btn_frame, text="1. Select Ring Area",
                                 command=self.pick_area, width=20,
                                 bg="#16213e", fg="white", relief="flat",
                                 activebackground="#0f3460", cursor="hand2")
        self.sel_btn.grid(row=0, column=0, padx=6, pady=4)

        self.tog_btn = tk.Button(btn_frame, text="2. Start  [F1]",
                                 command=self.toggle, width=20,
                                 bg="#16213e", fg="white", relief="flat",
                                 activebackground="#0f3460", cursor="hand2")
        self.tog_btn.grid(row=1, column=0, padx=6, pady=4)

        sep = tk.Frame(root, height=1, bg="#333355")
        sep.pack(fill="x", padx=14, pady=4)

        info = tk.Frame(root, bg="#1a1a2e")
        info.pack(pady=6, padx=14, fill="x")

        def row(label, r):
            tk.Label(info, text=label, font=("Arial", 10),
                     bg="#1a1a2e", fg="#aaaaaa", anchor="w", width=12).grid(row=r, column=0, sticky="w")
            var = tk.StringVar(value="---")
            lbl = tk.Label(info, textvariable=var, font=("Arial", 10, "bold"),
                           bg="#1a1a2e", fg="white", anchor="w")
            lbl.grid(row=r, column=1, sticky="w")
            return var, lbl

        self.v_status, self.l_status = row("Status:",   0)
        self.v_hit,    self.l_hit    = row("Last Hit:",  1)
        self.v_red,    _             = row("Red px:",    2)
        self.v_surge,  self.l_surge  = row("Surge px:", 3)

        tk.Label(root, text="F1 = Start/Pause    F2 = Quit",
                 font=("Arial", 9), bg="#1a1a2e", fg="#555577").pack(pady=(4, 14))

        keyboard.add_hotkey("f1", self.toggle)
        keyboard.add_hotkey("f2", self.quit_app)

        self.update_ui()

    def pick_area(self):
        self.root.withdraw()
        time.sleep(0.3)
        ok = select_area()
        self.root.deiconify()
        if ok and region:
            x, y, w, h = region
            self.region_lbl.config(
                text=f"Region: ({x},{y}) {w}×{h}px", fg="#44ff88")
        else:
            self.region_lbl.config(text="No region selected", fg="#aaaaaa")

    def toggle(self):
        global running
        running = not running

    def quit_app(self):
        global quit_flag
        quit_flag = True
        self.root.destroy()

    def update_ui(self):
        if quit_flag:
            return

        # Status color
        s = status_text
        self.v_status.set(s)
        if s == "RUNNING":  self.l_status.config(fg="#44ff88")
        elif s == "WAITING": self.l_status.config(fg="#ffdd44")
        else:               self.l_status.config(fg="#888888")

        # Toggle button label
        self.tog_btn.config(text="Pause  [F1]" if running else "Start  [F1]")

        # Hit color
        hit = last_hit
        self.v_hit.set(hit)
        if "PERFECT" in hit:   self.l_hit.config(fg="#ffd700")
        elif "NICE" in hit:    self.l_hit.config(fg="#44ff88")
        else:                  self.l_hit.config(fg="#888888")

        # Pixel counts
        self.v_red.set(str(last_red))
        self.v_surge.set(str(last_surge))
        if last_surge > 300:   self.l_surge.config(fg="#ff4444")
        else:                  self.l_surge.config(fg="white")

        self.root.after(100, self.update_ui)

# ─── Entry Point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    t = threading.Thread(target=macro_loop, daemon=True)
    t.start()

    root = tk.Tk()
    app = App(root)
    root.mainloop()

    quit_flag = True
