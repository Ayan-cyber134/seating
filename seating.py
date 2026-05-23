import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog, colorchooser
import json
import random
import math
from typing import List, Tuple, Optional, Dict, Union


class Classroom:
    """Holds layout, student list, and current assignment.
    assignment: seat_idx -> list of student_indices (multi-student support)
    """
    def __init__(self, name="New Classroom", seat_capacity=2):
        self.name = name
        self.seats: List[Tuple[float, float]] = []          # (x, y) canvas coordinates
        self.students: List[str] = []                       # student names
        self.assignment: Dict[int, List[int]] = {}          # seat_idx -> list of student indices
        self.seat_capacity = seat_capacity                  # max students per seat

    def to_dict(self):
        return {
            "name": self.name,
            "seats": self.seats,
            "students": self.students,
            "assignment": {str(k): v for k, v in self.assignment.items()},
            "seat_capacity": self.seat_capacity
        }

    @classmethod
    def from_dict(cls, d):
        cap = d.get("seat_capacity", 2)
        c = cls(d["name"], cap)
        c.seats = d.get("seats", [])
        c.students = d.get("students", [])
        c.assignment = {int(k): v for k, v in d.get("assignment", {}).items()}
        return c

    def copy(self, new_name):
        """Return a deep copy with a new name."""
        c = Classroom(new_name, self.seat_capacity)
        c.seats = [tuple(pos) for pos in self.seats]
        c.students = list(self.students)
        c.assignment = {k: list(v) for k, v in self.assignment.items()}
        return c

    def clear_assignment(self):
        self.assignment.clear()

    def total_assigned(self):
        return sum(len(v) for v in self.assignment.values())

    def randomise(self):
        """Shuffle students and fill seats according to capacity."""
        self.assignment.clear()
        if not self.seats or not self.students:
            return
        shuffled = random.sample(self.students, len(self.students))
        seat_idx = 0
        student_idx = 0
        while student_idx < len(shuffled) and seat_idx < len(self.seats):
            
            group = []
            for _ in range(self.seat_capacity):
                if student_idx >= len(shuffled):
                    break
                group.append(self.students.index(shuffled[student_idx]))
                student_idx += 1
            self.assignment[seat_idx] = group
            seat_idx += 1

    def exam_spread(self):
        """Assign groups of students to well separated seats."""
        if not self.seats or not self.students:
            self.assignment.clear()
            return
        n_seats = len(self.seats)
        n_students = len(self.students)
        
        n_groups = math.ceil(n_students / self.seat_capacity)
        if n_groups == 0:
            self.assignment.clear()
            return
        k = min(n_groups, n_seats)

        
        dist_sq = [[0.0] * n_seats for _ in range(n_seats)]
        for i in range(n_seats):
            xi, yi = self.seats[i]
            for j in range(i + 1, n_seats):
                dx = xi - self.seats[j][0]
                dy = yi - self.seats[j][1]
                d2 = dx * dx + dy * dy
                dist_sq[i][j] = d2
                dist_sq[j][i] = d2

        
        chosen_seats = [0]
        remaining = set(range(n_seats)) - {0}
        while len(chosen_seats) < k:
            best_seat = -1
            best_min_dist = -1.0
            for s in remaining:
                min_d = min(dist_sq[s][c] for c in chosen_seats)
                if min_d > best_min_dist:
                    best_min_dist = min_d
                    best_seat = s
            if best_seat == -1:
                break
            chosen_seats.append(best_seat)
            remaining.remove(best_seat)

        
        self.assignment.clear()
        student_idx = 0
        for seat_idx in chosen_seats:
            group = []
            for _ in range(self.seat_capacity):
                if student_idx >= n_students:
                    break
                group.append(student_idx)
                student_idx += 1
            self.assignment[seat_idx] = group
            if student_idx >= n_students:
                break

    def students_at_seat(self, seat_idx) -> List[str]:
        """Return list of student names assigned to the seat."""
        if seat_idx in self.assignment:
            return [self.students[i] for i in self.assignment[seat_idx] if 0 <= i < len(self.students)]
        return []

    def unassigned_students(self) -> List[int]:
        """Return indices of students not currently assigned to any seat."""
        assigned_set = set()
        for indices in self.assignment.values():
            assigned_set.update(indices)
        return [i for i in range(len(self.students)) if i not in assigned_set]



class SeatingApp(tk.Tk):
    SEAT_WIDTH = 90
    SEAT_HEIGHT = 50
    MIN_SEAT_DIST = 60

    def __init__(self):
        super().__init__()
        self.title("Classroom Seat Randomiser")
        self.geometry("1150x750")
        self.configure(bg='#f0f0f0')

        self.classrooms: List[Classroom] = []
        self.current_classroom = None
        self.classroom_file = None

        
        self.add_seat_mode = False
        self.selected_seat = None
        self.drag_data = {"item": None, "seat_idx": None, "start_x": 0, "start_y": 0}

        
        self.canvas_bg = "#ffffff"
        self.seat_fill = "#e6f2ff"
        self.seat_selected_fill = "#b3d9ff"
        self.seat_outline = "#a0b9ce"
        self.seat_selected_outline = "#2a7de1"
        self.text_fill = "#003366"

        self._setup_menu()
        self._setup_styles()
        self._setup_ui()
        self._bind_shortcuts()

        self.add_classroom(Classroom("Classroom 1", seat_capacity=2))

    
    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TButton', padding=6, font=('Segoe UI', 9))
        style.configure('TLabel', font=('Segoe UI', 9))
        style.configure('Toolbar.TFrame', background='#e9ecef')

    
    def _setup_menu(self):
        menubar = tk.Menu(self)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Save Classroom", command=self.save_classroom)
        file_menu.add_command(label="Load Classroom", command=self.load_classroom)
        file_menu.add_separator()
        file_menu.add_command(label="Export All Classrooms", command=self.export_full)
        file_menu.add_command(label="Import Classrooms", command=self.import_full)
        menubar.add_cascade(label="File", menu=file_menu)

        
        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="Change Seat Colour", command=self._change_seat_colour)
        settings_menu.add_command(label="Change Background Colour", command=self._change_bg_colour)
        settings_menu.add_command(label="Set Seat Capacity", command=self._set_seat_capacity)
        menubar.add_cascade(label="Settings", menu=settings_menu)

        self.config(menu=menubar)

    def _bind_shortcuts(self):
        self.bind("<Escape>", lambda e: self._deselect_seat())
        self.bind("<Delete>", lambda e: self._delete_selected_seat())

    
    def _setup_ui(self):
        main_pw = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        main_pw.pack(fill=tk.BOTH, expand=True)

        
        left_frame = ttk.Frame(main_pw, width=270)
        main_pw.add(left_frame, weight=0)

        
        ttk.Label(left_frame, text="📚 Classrooms", font=('Segoe UI', 11, 'bold')).pack(pady=(10,0), padx=10, anchor='w')
        self.class_listbox = tk.Listbox(left_frame, height=6, activestyle='dotbox',
                                        relief='flat', borderwidth=1, highlightthickness=1,
                                        selectbackground='#cce5ff', font=('Segoe UI', 9))
        self.class_listbox.pack(fill=tk.X, padx=10, pady=5)
        self.class_listbox.bind("<<ListboxSelect>>", self._on_classroom_select)

        btn_frame = ttk.Frame(left_frame)
        btn_frame.pack(fill=tk.X, padx=10)
        ttk.Button(btn_frame, text="New", command=self._new_classroom).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        ttk.Button(btn_frame, text="Copy", command=self._duplicate_classroom).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        ttk.Button(btn_frame, text="Del", command=self._delete_classroom).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)

        
        ttk.Label(left_frame, text="👥 Class List", font=('Segoe UI', 11, 'bold')).pack(pady=(15,0), padx=10, anchor='w')
        self.classlist_text = tk.Text(left_frame, height=8, wrap=tk.WORD,
                                      relief='flat', borderwidth=1, highlightthickness=1,
                                      font=('Consolas', 9))
        self.classlist_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        ttk.Button(left_frame, text="Apply Classlist", command=self._apply_classlist).pack(pady=(0,10))

        
        ttk.Label(left_frame, text="📋 Unassigned", font=('Segoe UI', 9, 'italic')).pack(padx=10, anchor='w')
        self.unassigned_listbox = tk.Listbox(left_frame, height=4, relief='flat', borderwidth=1,
                                             highlightthickness=1, selectbackground='#e0e0e0',
                                             font=('Segoe UI', 9))
        self.unassigned_listbox.pack(fill=tk.X, padx=10, pady=(0,5))
        self.unassigned_listbox.bind("<Double-Button-1>", lambda e: self._assign_unassigned_to_seat())
        ttk.Label(left_frame, text="Double‑click to assign to selected seat",
                  font=('Segoe UI', 8, 'italic')).pack(padx=10)

      
        right_frame = ttk.Frame(main_pw)
        main_pw.add(right_frame, weight=1)

        
        toolbar = ttk.Frame(right_frame, style='Toolbar.TFrame', relief='ridge', borderwidth=1)
        toolbar.pack(fill=tk.X, padx=5, pady=(5,0))

        self.add_seat_btn = ttk.Button(toolbar, text="➕ Add Seat", command=self._toggle_add_seat)
        self.add_seat_btn.pack(side=tk.LEFT, padx=3, pady=3)
        ttk.Button(toolbar, text="🎲 Randomise", command=self._randomise).pack(side=tk.LEFT, padx=3, pady=3)
        ttk.Button(toolbar, text="📏 Exam Spread", command=self._exam_spread).pack(side=tk.LEFT, padx=3, pady=3)
        ttk.Button(toolbar, text="❌ Clear Sel.", command=self._deselect_seat).pack(side=tk.LEFT, padx=3, pady=3)
        ttk.Button(toolbar, text="🗑️ Clear All Assign.", command=self._clear_assignments).pack(side=tk.LEFT, padx=3, pady=3)

        
        self.canvas = tk.Canvas(right_frame, bg=self.canvas_bg, relief='sunken', borderwidth=2,
                                highlightthickness=1, highlightbackground='#aaa')
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        
        self.canvas.bind("<Button-1>", self._canvas_click)
        self.canvas.bind("<B1-Motion>", self._canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._canvas_release)
        self.canvas.bind("<Button-3>", self._canvas_right_click)

        
        self.status_var = tk.StringVar()
        status_bar = ttk.Label(self, textvariable=self.status_var, relief='sunken', anchor='w',
                               padding=(10, 3), font=('Segoe UI', 9))
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.refresh_ui()

  
    def add_classroom(self, classroom):
        self.classrooms.append(classroom)
        self.class_listbox.insert(tk.END, classroom.name)
        if len(self.classrooms) == 1:
            self.class_listbox.selection_set(0)
            self.current_classroom = classroom
            self.refresh_ui()

    def _on_classroom_select(self, event=None):
        sel = self.class_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        self._save_current_state_to_classroom()
        self.current_classroom = self.classrooms[idx]
        self.refresh_ui()

    def _save_current_state_to_classroom(self):
        if self.current_classroom is None:
            return
        self._sync_seats_from_canvas()

    def _sync_seats_from_canvas(self):
        seats_new = []
        for item in self.canvas.find_withtag("seat"):
            coords = self.canvas.coords(item)
            cx = (coords[0] + coords[2]) / 2
            cy = (coords[1] + coords[3]) / 2
            seats_new.append((cx, cy))
        self.current_classroom.seats = seats_new

    def refresh_ui(self):
        self._deselect_seat()
        self.add_seat_mode = False
        self._update_add_seat_button_text()

        self.classlist_text.delete("1.0", tk.END)
        if self.current_classroom:
            self.classlist_text.insert("1.0", "\n".join(self.current_classroom.students))

        self.canvas.delete("all")
        self.canvas.configure(bg=self.canvas_bg)
        if self.current_classroom:
            for idx, (x, y) in enumerate(self.current_classroom.seats):
                self._draw_seat(idx, x, y)
        self._update_unassigned_list()
        self._update_status()

    def _draw_seat(self, seat_idx, x, y, selected=False):
        w, h = self.SEAT_WIDTH, self.SEAT_HEIGHT
        x1, y1 = x - w/2, y - h/2
        x2, y2 = x + w/2, y + h/2
        tags = ("seat", f"seat_{seat_idx}")
        fill = self.seat_selected_fill if selected else self.seat_fill
        outline = self.seat_selected_outline if selected else self.seat_outline
        self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline,
                                     width=2, tags=tags, activefill="#d0e6ff")

    
        names = self.current_classroom.students_at_seat(seat_idx)
        if names:
            if len(names) == 1:
                display = names[0]
            else:
                display = "\n".join(names)
        else:
            display = f"S{seat_idx+1}"
        self.canvas.create_text(x, y, text=display, tags=("label", f"seat_{seat_idx}"),
                                font=("Segoe UI", 8, "bold" if names else "normal"),
                                fill=self.text_fill, justify='center')

    def _update_unassigned_list(self):
        self.unassigned_listbox.delete(0, tk.END)
        if self.current_classroom:
            for i in self.current_classroom.unassigned_students():
                self.unassigned_listbox.insert(tk.END, self.current_classroom.students[i])

    def _update_status(self):
        if self.current_classroom:
            seats = len(self.current_classroom.seats)
            students = len(self.current_classroom.students)
            assigned = self.current_classroom.total_assigned()
            cap = self.current_classroom.seat_capacity
            self.status_var.set(
                f"📌 {self.current_classroom.name}  |  Seats: {seats} (max {cap}/seat)  |  Students: {students}  |  Assigned: {assigned}"
            )
        else:
            self.status_var.set("No classroom loaded")
          

    def _new_classroom(self):
        name = simpledialog.askstring("New Classroom", "Enter classroom name:", parent=self)
        if name:
            self._save_current_state_to_classroom()
            cap = self.current_classroom.seat_capacity if self.current_classroom else 2
            self.add_classroom(Classroom(name, cap))
            self.class_listbox.selection_clear(0, tk.END)
            self.class_listbox.selection_set(tk.END)
            self._on_classroom_select()

    def _duplicate_classroom(self):
        if not self.current_classroom:
            return
        name = simpledialog.askstring("Duplicate", "New name:", parent=self,
                                      initialvalue=self.current_classroom.name + " copy")
        if name:
            self._save_current_state_to_classroom()
            self.add_classroom(self.current_classroom.copy(name))
            self.class_listbox.selection_clear(0, tk.END)
            self.class_listbox.selection_set(tk.END)
            self._on_classroom_select()

    def _delete_classroom(self):
        if len(self.classrooms) <= 1:
            messagebox.showwarning("Delete", "Cannot delete the last classroom.")
            return
        sel = self.class_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if messagebox.askyesno("Delete", f"Delete '{self.classrooms[idx].name}'?"):
            del self.classrooms[idx]
            self.class_listbox.delete(idx)
            if idx >= len(self.classrooms):
                idx = len(self.classrooms) - 1
            self.class_listbox.selection_set(idx)
            self.current_classroom = self.classrooms[idx]
            self.refresh_ui()

    def _apply_classlist(self):
        if not self.current_classroom:
            return
        text = self.classlist_text.get("1.0", "end-1c")
        students = [line.strip() for line in text.splitlines() if line.strip()]
        self.current_classroom.students = students
        self.current_classroom.clear_assignment()
        self.refresh_ui() 
      

    def _toggle_add_seat(self):
        self.add_seat_mode = not self.add_seat_mode
        self._deselect_seat()
        self._update_add_seat_button_text()

    def _update_add_seat_button_text(self):
        if self.add_seat_mode:
            self.add_seat_btn.config(text="✖ Adding… (click canvas)")
        else:
            self.add_seat_btn.config(text="➕ Add Seat")

    def _seat_at_position(self, x, y):
        for idx, (cx, cy) in enumerate(self.current_classroom.seats):
            w, h = self.SEAT_WIDTH, self.SEAT_HEIGHT
            x1, y1 = cx - w/2, cy - h/2
            x2, y2 = cx + w/2, cy + h/2
            if x1 <= x <= x2 and y1 <= y <= y2:
                return idx
        return None

    def _canvas_click(self, event):
        if not self.current_classroom:
            return
        clicked_seat = self._seat_at_position(event.x, event.y)
        if clicked_seat is not None:
            if self.add_seat_mode:
                self.add_seat_mode = False
                self._update_add_seat_button_text()
            self._on_seat_click(clicked_seat)
            return
        if self.add_seat_mode:
            self._add_seat_at(event.x, event.y)
        else:
            self._deselect_seat()

    def _on_seat_click(self, seat_idx):
        if self.selected_seat is None:
            self.selected_seat = seat_idx
            self._redraw_seats()
        elif self.selected_seat == seat_idx:
            self._deselect_seat()
        else:
        
            self._swap_seats(self.selected_seat, seat_idx)
            self._deselect_seat()

    def _swap_seats(self, idx1, idx2):
        if not self.current_classroom:
            return
        assign = self.current_classroom.assignment
        g1 = assign.pop(idx1, [])
        g2 = assign.pop(idx2, [])
        if g2:
            assign[idx1] = g2
        if g1:
            assign[idx2] = g1
        self.refresh_ui()

    def _deselect_seat(self):
        self.selected_seat = None
        self._redraw_seats()

    def _redraw_seats(self):
        self.canvas.delete("all")
        if self.current_classroom:
            for idx, (x, y) in enumerate(self.current_classroom.seats):
                self._draw_seat(idx, x, y, selected=(idx == self.selected_seat))

    def _add_seat_at(self, x, y):
        if not self.current_classroom:
            return
        for (sx, sy) in self.current_classroom.seats:
            if math.hypot(x - sx, y - sy) < self.MIN_SEAT_DIST:
                messagebox.showwarning("Too close", f"Seats must be at least {self.MIN_SEAT_DIST} px apart.")
                return
        self.current_classroom.seats.append((x, y))
        self.refresh_ui()

    def _canvas_right_click(self, event):
        seat_idx = self._seat_at_position(event.x, event.y)
        if seat_idx is not None:
            self._delete_seat(seat_idx)

    def _delete_seat(self, seat_idx):
        if messagebox.askyesno("Delete Seat", f"Delete seat {seat_idx+1}?"):
            del self.current_classroom.seats[seat_idx]
            new_assign = {}
            for old_idx, stu_list in self.current_classroom.assignment.items():
                if old_idx > seat_idx:
                    new_assign[old_idx - 1] = stu_list
                elif old_idx < seat_idx:
                    new_assign[old_idx] = stu_list
            self.current_classroom.assignment = new_assign
            self._deselect_seat()
            self.refresh_ui()

    def _delete_selected_seat(self):
        if self.selected_seat is not None:
            self._delete_seat(self.selected_seat)


    def _canvas_drag(self, event):
        if not self.current_classroom or self.add_seat_mode or self.selected_seat is not None:
            return
        if self.drag_data["item"] is None:
            seat_idx = self._seat_at_position(event.x, event.y)
            if seat_idx is not None:
                self.drag_data["seat_idx"] = seat_idx
                self.drag_data["start_x"] = event.x
                self.drag_data["start_y"] = event.y
                items = self.canvas.find_withtag(f"seat_{seat_idx}")
                if items:
                    self.drag_data["item"] = items[0]
        if self.drag_data["item"]:
            dx = event.x - self.drag_data["start_x"]
            dy = event.y - self.drag_data["start_y"]
            seat_idx = self.drag_data["seat_idx"]
            for item in self.canvas.find_withtag(f"seat_{seat_idx}"):
                self.canvas.move(item, dx, dy)
            self.drag_data["start_x"] = event.x
            self.drag_data["start_y"] = event.y

    def _canvas_release(self, event):
        if self.drag_data["item"]:
            seat_idx = self.drag_data["seat_idx"]
            rect = self.drag_data["item"]
            coords = self.canvas.coords(rect)
            cx = (coords[0] + coords[2]) / 2
            cy = (coords[1] + coords[3]) / 2
            self.current_classroom.seats[seat_idx] = (cx, cy)
            self.drag_data = {"item": None, "seat_idx": None, "start_x": 0, "start_y": 0}
            self._redraw_seats()

  
    def _randomise(self):
        if self.current_classroom:
            self.current_classroom.randomise()
            self.refresh_ui()

    def _exam_spread(self):
        if self.current_classroom:
            self.current_classroom.exam_spread()
            self.refresh_ui()

    def _clear_assignments(self):
        if self.current_classroom:
            self.current_classroom.clear_assignment()
            self.refresh_ui()

    def _assign_unassigned_to_seat(self):
        if self.selected_seat is None:
            messagebox.showinfo("Info", "First select a seat by clicking it.")
            return
        sel = self.unassigned_listbox.curselection()
        if not sel or not self.current_classroom:
            return
        student_name = self.unassigned_listbox.get(sel[0])
        try:
            student_idx = self.current_classroom.students.index(student_name)
        except ValueError:
            return
    
        assign = self.current_classroom.assignment
        current = assign.get(self.selected_seat, [])
        if len(current) >= self.current_classroom.seat_capacity:
            messagebox.showinfo("Full", f"Seat can only hold {self.current_classroom.seat_capacity} students.")
            return
        current.append(student_idx)
        assign[self.selected_seat] = current
        self.refresh_ui()

    
    def _change_seat_colour(self):
        col = colorchooser.askcolor(title="Choose seat fill colour",
                                    initialcolor=self.seat_fill)
        if col[1]:
            self.seat_fill = col[1]
            
            self.refresh_ui()

    def _change_bg_colour(self):
        col = colorchooser.askcolor(title="Choose canvas background colour",
                                    initialcolor=self.canvas_bg)
        if col[1]:
            self.canvas_bg = col[1]
            self.canvas.configure(bg=self.canvas_bg)
            self.refresh_ui()

    def _set_seat_capacity(self):
        if not self.current_classroom:
            return
        cap = simpledialog.askinteger("Seat Capacity",
                                      "Max students per seat (1-4):",
                                      parent=self,
                                      minvalue=1, maxvalue=4,
                                      initialvalue=self.current_classroom.seat_capacity)
        if cap:
            self.current_classroom.seat_capacity = cap
            
            for seat_idx, lst in list(self.current_classroom.assignment.items()):
                if len(lst) > cap:
                    lst = lst[:cap]
                    self.current_classroom.assignment[seat_idx] = lst
            self.refresh_ui()

    
    def save_classroom(self):
        if not self.current_classroom:
            return
        self._save_current_state_to_classroom()
        path = filedialog.asksaveasfilename(defaultextension=".json",
                                            filetypes=[("JSON files", "*.json")])
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(self.current_classroom.to_dict(), f, indent=2)
            messagebox.showinfo("Saved", f"Saved to {path}")

    def load_classroom(self):
        path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if not path:
            return
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            new_cls = Classroom.from_dict(data)
            self._save_current_state_to_classroom()
            self.add_classroom(new_cls)
            self.class_listbox.selection_clear(0, tk.END)
            self.class_listbox.selection_set(tk.END)
            self._on_classroom_select()
            messagebox.showinfo("Loaded", f"Loaded from {path}")
        except Exception as e:
            messagebox.showerror("Error", f"Could not load file:\n{e}")

    def export_full(self):
        self._save_current_state_to_classroom()
        path = filedialog.asksaveasfilename(defaultextension=".json",
                                            filetypes=[("JSON files", "*.json")])
        if not path:
            return
        export_data = [c.to_dict() for c in self.classrooms]
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2)
        messagebox.showinfo("Exported", f"All classrooms exported to {path}")

    def import_full(self):
        path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if not path:
            return
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if not isinstance(data, list):
                raise ValueError("File must contain a list of classrooms.")
            self._save_current_state_to_classroom()
            for cdata in data:
                self.add_classroom(Classroom.from_dict(cdata))
            self.class_listbox.selection_clear(0, tk.END)
            self.class_listbox.selection_set(tk.END)
            self._on_classroom_select()
            messagebox.showinfo("Imported", f"Imported {len(data)} classroom(s).")
        except Exception as e:
            messagebox.showerror("Error", f"Import failed:\n{e}")


if __name__ == "__main__":
    app = SeatingApp()
    app.mainloop()
