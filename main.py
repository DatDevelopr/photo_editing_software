# main.py
import cv2
import numpy as np
import customtkinter as ctk
from PIL import Image, ImageTk
import tkinter.filedialog as fd
import tkinter.messagebox as mb
import tkinter.simpledialog as sd
import tkinter.colorchooser as cc
import os

# Cấu hình giao diện
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class ImageEditor(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("PaintPro - Vẽ & Xử lý ảnh")
        self.geometry("1200x750")
        self.minsize(800, 600)

        # Biến trạng thái
        self.img = None
        self.original = None
        self.history = []
        self.history_index = -1
        self.max_history = 20

        self.drawing = False
        self.current_tool = "pencil"
        self.brush_size = 3
        self.brush_color = (0, 255, 0)  # BGR

        self.crop_start = None
        self.crop_end = None
        self.crop_rect_id = None
        self.is_cropping = False

        self.preview_img = None  # Ảnh tạm để xem trước (độ sáng, tương phản)

        self.setup_ui()
        self.create_canvas()
        self.bind_shortcuts()

    def bind_shortcuts(self):
        self.bind("<Control-z>", lambda e: self.undo())
        self.bind("<Control-y>", lambda e: self.redo())
        self.bind("<Control-o>", lambda e: self.open_image())
        self.bind("<Control-s>", lambda e: self.save_image())

    def setup_ui(self):
        # === Toolbar trái ===
        tool_frame = ctk.CTkFrame(self, width=80)
        tool_frame.pack(side="left", fill="y")
        tool_frame.pack_propagate(False)

        tools = [
            ("pencil", "Bút"),
            ("line", "Đường"),
            ("rectangle", "HCN"),
            ("circle", "Tròn"),
            ("text", "Chữ"),
            ("insert", "Chèn"),
            ("crop", "Cắt")
        ]
        self.tool_buttons = {}
        for tool, label in tools:
            btn = ctk.CTkButton(
                tool_frame,
                text=label,
                width=60, height=60,
                fg_color="transparent",
                font=("Arial", 10, "bold"),
                command=lambda t=tool: self.select_tool(t)
            )
            btn.pack(pady=4, padx=10)
            self.tool_buttons[tool] = btn

        # === Menu trên ===
        menu_frame = ctk.CTkFrame(self, height=50)
        menu_frame.pack(side="top", fill="x")
        menu_frame.pack_propagate(False)

        ctk.CTkButton(menu_frame, text="Mở", command=self.open_image, width=80).pack(side="left", padx=5, pady=8)
        ctk.CTkButton(menu_frame, text="Lưu", command=self.save_image, width=80).pack(side="left", padx=5, pady=8)
        ctk.CTkButton(menu_frame, text="Undo", command=self.undo, width=80).pack(side="left", padx=5, pady=8)
        ctk.CTkButton(menu_frame, text="Redo", command=self.redo, width=80).pack(side="left", padx=5, pady=8)

        ctk.CTkLabel(menu_frame, text="Cỡ bút:").pack(side="right", padx=5)
        self.size_slider = ctk.CTkSlider(menu_frame, from_=1, to=50, number_of_steps=49, width=120,
                                         command=lambda v: setattr(self, 'brush_size', int(v)))
        self.size_slider.set(3)
        self.size_slider.pack(side="right", padx=5)

        self.color_btn = ctk.CTkButton(menu_frame, text="Màu", width=60, command=self.choose_color)
        self.color_btn.pack(side="right", padx=5)

        # === Panel xử lý ảnh (phải) ===
        process_frame = ctk.CTkFrame(self, width=220)
        process_frame.pack(side="right", fill="y", padx=5, pady=5)
        process_frame.pack_propagate(False)

        ctk.CTkLabel(process_frame, text="XỬ LÝ ẢNH", font=("Arial", 14, "bold")).pack(pady=10)

        ctk.CTkButton(process_frame, text="Xoay 90°", command=self.rotate_90).pack(fill="x", padx=15, pady=3)
        ctk.CTkButton(process_frame, text="Lật ngang", command=self.flip_horizontal).pack(fill="x", padx=15, pady=3)
        ctk.CTkButton(process_frame, text="Lật dọc", command=self.flip_vertical).pack(fill="x", padx=15, pady=3)

        # Độ sáng & tương phản
        ctk.CTkLabel(process_frame, text="Độ sáng").pack(pady=(10, 0))
        self.brightness_slider = ctk.CTkSlider(process_frame, from_=-150, to=150, command=self.preview_brightness_contrast)
        self.brightness_slider.set(0)
        self.brightness_slider.pack(fill="x", padx=20, pady=2)

        ctk.CTkLabel(process_frame, text="Độ tương phản").pack()
        self.contrast_slider = ctk.CTkSlider(process_frame, from_=0.1, to=3.0, command=self.preview_brightness_contrast)
        self.contrast_slider.set(1.0)
        self.contrast_slider.pack(fill="x", padx=20, pady=2)

        ctk.CTkButton(process_frame, text="Áp dụng", command=self.apply_brightness_contrast,
                      fg_color="green").pack(fill="x", padx=15, pady=5)

        ctk.CTkButton(process_frame, text="Khử nhiễu", command=self.denoise).pack(fill="x", padx=15, pady=5)
        ctk.CTkButton(process_frame, text="Làm nét", command=self.sharpen).pack(fill="x", padx=15, pady=3)

        # === Status bar ===
        self.status = ctk.CTkLabel(self, text="Sẵn sàng", anchor="w", padx=10)
        self.status.pack(side="bottom", fill="x", pady=2)

    def create_canvas(self):
        self.canvas_frame = ctk.CTkFrame(self)
        self.canvas_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.canvas = ctk.CTkCanvas(self.canvas_frame, bg="#1e1e1e", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Configure>", self.on_resize)

        self.img_id = None
        self.overlay_ids = []

    def select_tool(self, tool):
        self.current_tool = tool
        for t, btn in self.tool_buttons.items():
            btn.configure(fg_color=("#3a7ebf", "#1f6aa5") if t == tool else "transparent")
        self.status.configure(text=f"Công cụ: {tool.capitalize()}")

        if tool == "crop":
            self.status.configure(text="Kéo chuột để chọn vùng cắt → Nhả chuột để xác nhận")

    def choose_color(self):
        color = cc.askcolor(title="Chọn màu bút", color=self.bgr_to_rgb(self.brush_color))[0]
        if color:
            self.brush_color = (int(color[2]), int(color[1]), int(color[0]))  # RGB → BGR

    def bgr_to_rgb(self, bgr):
        return (bgr[2], bgr[1], bgr[0])

    def open_image(self):
        path = fd.askopenfilename(
            title="Mở ảnh",
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.bmp *.tiff")]
        )
        if not path:
            return
        img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            mb.showerror("Lỗi", "Không thể mở file ảnh!")
            return

        self.img = img
        self.original = img.copy()
        self.history = [img.copy()]
        self.history_index = 0
        self.display_image()
        self.status.configure(text=f"Đã mở: {os.path.basename(path)}")

    def save_image(self):
        if self.img is None:
            return
        path = fd.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("BMP", "*.bmp")]
        )
        if path:
            ext = path.lower().split(".")[-1]
            if ext in ["jpg", "jpeg"]:
                cv2.imencode('.jpg', self.img, [int(cv2.IMWRITE_JPEG_QUALITY), 95])[1].tofile(path)
            else:
                cv2.imencode(f'.{ext}', self.img)[1].tofile(path)
            self.status.configure(text=f"Đã lưu: {os.path.basename(path)}")

    def add_to_history(self):
        if self.img is None:
            return
        self.history = self.history[:self.history_index + 1]
        self.history.append(self.img.copy())
        if len(self.history) > self.max_history:
            self.history.pop(0)
        else:
            self.history_index += 1

    def undo(self):
        if self.history_index > 0:
            self.history_index -= 1
            self.img = self.history[self.history_index].copy()
            self.display_image()

    def redo(self):
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            self.img = self.history[self.history_index].copy()
            self.display_image()

    def display_image(self):
        if self.img is None:
            if self.img_id:
                self.canvas.delete(self.img_id)
            return

        h, w = self.img.shape[:2]
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        if cw < 10 or ch < 10:
            return

        scale = min(cw / w, ch / h)
        nw, nh = int(w * scale), int(h * scale)
        resized = cv2.resize(self.img, (nw, nh), interpolation=cv2.INTER_AREA)
        img_rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        self.photo = ImageTk.PhotoImage(Image.fromarray(img_rgb))

        if self.img_id:
            self.canvas.delete(self.img_id)
        self.img_id = self.canvas.create_image(cw // 2, ch // 2, image=self.photo)

    def get_scale(self):
        if self.img is None or self.canvas.winfo_width() < 10:
            return 1.0
        h, w = self.img.shape[:2]
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        return min(cw / w, ch / h)

    def on_resize(self, event):
        self.display_image()

    def on_click(self, event):
        if self.img is None:
            return
        scale = self.get_scale()
        x, y = int(event.x / scale), int(event.y / scale)

        if self.current_tool == "crop":
            self.crop_start = (x, y)
            self.is_cropping = True
            return

        self.drawing = True
        self.start_x, self.start_y = x, y

        if self.current_tool == "text":
            text = sd.askstring("Chèn chữ", "Nhập nội dung:")
            if text:
                font_scale = self.brush_size / 3.0
                thickness = max(1, self.brush_size // 2)
                cv2.putText(self.img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX,
                            font_scale, self.brush_color, thickness)
                self.add_to_history()
                self.display_image()

        elif self.current_tool == "insert":
            path = fd.askopenfilename(filetypes=[("Image", "*.png *.jpg *.jpeg")])
            if path:
                overlay = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                if overlay is not None:
                    self.overlay_image(overlay, x, y)

    def on_drag(self, event):
        if self.img is None or not self.drawing:
            return
        scale = self.get_scale()
        x, y = int(event.x / scale), int(event.y / scale)

        if self.current_tool == "crop" and self.crop_start:
            if self.crop_rect_id:
                self.canvas.delete(self.crop_rect_id)
            x1, y1 = self.crop_start
            self.crop_rect_id = self.canvas.create_rectangle(
                x1 * scale, y1 * scale, event.x, event.y,
                outline="#ff4444", width=2, dash=(4, 4)
            )
            return

        if self.current_tool == "pencil":
            cv2.line(self.img, (self.start_x, self.start_y), (x, y),
                     self.brush_color, self.brush_size)
            self.start_x, self.start_y = x, y
            self.display_image()

    def on_release(self, event):
        if self.img is None:
            return
        scale = self.get_scale()
        x, y = int(event.x / scale), int(event.y / scale)

        if self.current_tool == "crop" and self.crop_start:
            self.crop_end = (x, y)
            self.is_cropping = False
            if self.crop_rect_id:
                self.canvas.delete(self.crop_rect_id)
                self.crop_rect_id = None
            self.apply_crop()
            return

        if not self.drawing:
            return
        self.drawing = False
        x0, y0 = self.start_x, self.start_y

        if self.current_tool == "line":
            cv2.line(self.img, (x0, y0), (x, y), self.brush_color, self.brush_size)
        elif self.current_tool == "rectangle":
            cv2.rectangle(self.img, (x0, y0), (x, y), self.brush_color, self.brush_size)
        elif self.current_tool == "circle":
            radius = int(((x - x0) ** 2 + (y - y0) ** 2) ** 0.5)
            cv2.circle(self.img, (x0, y0), radius, self.brush_color, self.brush_size)

        if self.current_tool in ["line", "rectangle", "circle"]:
            self.add_to_history()
            self.display_image()

    def apply_crop(self):
        if not self.crop_start or not self.crop_end or self.img is None:
            return
        x1, y1 = self.crop_start
        x2, y2 = self.crop_end
        x1, x2 = sorted([x1, x2])
        y1, y2 = sorted([y1, y2])
        if x2 <= x1 or y2 <= y1:
            return
        cropped = self.img[y1:y2, x1:x2]
        if cropped.size == 0:
            return
        self.img = cropped
        self.add_to_history()
        self.display_image()
        self.crop_start = self.crop_end = None
        self.status.configure(text="Đã cắt ảnh")

    def rotate_90(self):
        if self.img is not None:
            self.img = cv2.rotate(self.img, cv2.ROTATE_90_CLOCKWISE)
            self.add_to_history()
            self.display_image()

    def flip_horizontal(self):
        if self.img is not None:
            self.img = cv2.flip(self.img, 1)
            self.add_to_history()
            self.display_image()

    def flip_vertical(self):
        if self.img is not None:
            self.img = cv2.flip(self.img, 0)
            self.add_to_history()
            self.display_image()

    def preview_brightness_contrast(self, val):
        if self.img is None:
            return
        alpha = self.contrast_slider.get()
        beta = int(self.brightness_slider.get())
        self.preview_img = cv2.convertScaleAbs(self.img, alpha=alpha, beta=beta)
        self.display_image_temp(self.preview_img)

    def apply_brightness_contrast(self):
        if self.preview_img is not None:
            self.img = self.preview_img.copy()
            self.preview_img = None
            self.add_to_history()
            self.display_image()
            self.status.configure(text="Đã áp dụng độ sáng & tương phản")

    def display_image_temp(self, img):
        h, w = img.shape[:2]
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        if cw < 10 or ch < 10:
            return
        scale = min(cw / w, ch / h)
        nw, nh = int(w * scale), int(h * scale)
        resized = cv2.resize(img, (nw, nh))
        img_rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        photo = ImageTk.PhotoImage(Image.fromarray(img_rgb))
        if self.img_id:
            self.canvas.delete(self.img_id)
        self.img_id = self.canvas.create_image(cw // 2, ch // 2, image=photo)
        self.canvas.image = photo  # Giữ tham chiếu

    def denoise(self):
        if self.img is None:
            return
        self.img = cv2.bilateralFilter(self.img, 9, 75, 75)
        self.add_to_history()
        self.display_image()

    def sharpen(self):
        if self.img is None:
            return
        kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
        self.img = cv2.filter2D(self.img, -1, kernel)
        self.img = np.clip(self.img, 0, 255).astype(np.uint8)
        self.add_to_history()
        self.display_image()

    def overlay_image(self, overlay, x, y):
        if overlay.shape[2] == 4:  # Có alpha
            overlay_rgb = overlay[:, :, :3]
            alpha = overlay[:, :, 3] / 255.0
            oh, ow = overlay.shape[:2]
            for i in range(oh):
                for j in range(ow):
                    if x + j >= self.img.shape[1] or y + i >= self.img.shape[0]:
                        continue
                    alpha_val = alpha[i, j]
                    if alpha_val > 0:
                        self.img[y + i, x + j] = (
                            alpha_val * overlay_rgb[i, j] +
                            (1 - alpha_val) * self.img[y + i, x + j]
                        )
        else:
            oh, ow = overlay.shape[:2]
            max_w = self.img.shape[1] - x
            max_h = self.img.shape[0] - y
            if max_w <= 0 or max_h <= 0:
                return
            overlay = cv2.resize(overlay, (min(ow, max_w), min(oh, max_h)))
            self.img[y:y + overlay.shape[0], x:x + overlay.shape[1]] = overlay

        self.add_to_history()
        self.display_image()


# === CHẠY ỨNG DỤNG ===
if __name__ == "__main__":
    app = ImageEditor()
    app.mainloop()