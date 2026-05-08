import os
import sys
import threading
import datetime
from pathlib import Path
from tkinter import (
    Tk, Frame, Button, Label, Entry, filedialog,
    messagebox, ttk, Menu, BooleanVar, StringVar, IntVar, LabelFrame, Canvas
)
from tkinter.scrolledtext import ScrolledText

import image_converter
import table_converter
import markdown_converter


def get_file_size(size_bytes: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def get_file_category(file_path: str) -> str:
    if image_converter.is_image_file(file_path):
        return 'image'
    elif table_converter.is_table_file(file_path):
        return 'table'
    elif markdown_converter.is_markdown_file(file_path):
        return 'markdown'
    return 'unknown'


class FileConverterApp:
    def __init__(self, root: Tk):
        self.root = root
        self.root.title("文件格式批量转换工具")
        self.root.geometry("1000x750")
        self.root.minsize(800, 600)
        
        self.files = []
        self.check_vars = {}
        self.is_converting = False
        
        self.image_quality_var = IntVar(value=90)
        self.png_compression_var = IntVar(value=6)
        self.scale_mode_var = StringVar(value='none')
        self.scale_percent_var = IntVar(value=100)
        self.max_width_var = IntVar(value=1920)
        self.max_height_var = IntVar(value=1080)
        
        self._create_menu()
        self._create_layout()
        self._bind_events()
    
    def _create_menu(self):
        menubar = Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="添加文件", command=self.add_files)
        file_menu.add_command(label="添加文件夹", command=self.add_folder)
        file_menu.add_separator()
        file_menu.add_command(label="清空列表", command=self.clear_all)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)
        
        help_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="关于", command=self.show_about)
    
    def _create_layout(self):
        main_frame = Frame(self.root)
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        left_frame = Frame(main_frame)
        left_frame.pack(side='left', fill='both', expand=True)
        
        right_container = Frame(main_frame, width=300)
        right_container.pack(side='right', fill='y', padx=(10, 0))
        right_container.pack_propagate(False)
        
        self.right_canvas = Canvas(right_container, width=300, highlightthickness=0)
        right_scrollbar = ttk.Scrollbar(right_container, orient='vertical', command=self.right_canvas.yview)
        
        self.right_scrollable_frame = Frame(self.right_canvas)
        
        self.right_scrollable_frame.bind(
            "<Configure>",
            lambda e: self.right_canvas.configure(scrollregion=self.right_canvas.bbox("all"))
        )
        
        self.right_canvas.create_window((0, 0), window=self.right_scrollable_frame, anchor="nw", width=300)
        self.right_canvas.configure(yscrollcommand=right_scrollbar.set)
        
        self.right_canvas.pack(side='left', fill='both', expand=True)
        right_scrollbar.pack(side='right', fill='y')
        
        self._is_mouse_in_right_panel = False
        
        def _on_enter_right_panel(event):
            self._is_mouse_in_right_panel = True
        
        def _on_leave_right_panel(event):
            self._is_mouse_in_right_panel = False
        
        def _on_mousewheel(event):
            if self._is_mouse_in_right_panel:
                self.right_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        
        self.right_canvas.bind("<Enter>", _on_enter_right_panel)
        self.right_canvas.bind("<Leave>", _on_leave_right_panel)
        self.right_scrollable_frame.bind("<Enter>", _on_enter_right_panel)
        self.right_scrollable_frame.bind("<Leave>", _on_leave_right_panel)
        self.root.bind_all("<MouseWheel>", _on_mousewheel)
        
        self._create_left_panel(left_frame)
        self._create_right_panel(self.right_scrollable_frame)
        self._create_bottom_panel()
    
    def _create_left_panel(self, parent: Frame):
        toolbar_frame = Frame(parent)
        toolbar_frame.pack(fill='x', pady=(0, 5))
        
        Button(toolbar_frame, text="添加文件", command=self.add_files, width=10).pack(side='left', padx=(0, 5))
        Button(toolbar_frame, text="添加文件夹", command=self.add_folder, width=10).pack(side='left', padx=(0, 5))
        Button(toolbar_frame, text="删除选中", command=self.delete_selected, width=10).pack(side='left', padx=(0, 5))
        Button(toolbar_frame, text="清空列表", command=self.clear_all, width=10).pack(side='left')
        
        columns = ('select', 'filename', 'size', 'format', 'category')
        self.tree = ttk.Treeview(parent, columns=columns, show='headings', selectmode='extended')
        
        self.tree.heading('select', text="选择")
        self.tree.heading('filename', text="文件名")
        self.tree.heading('size', text="大小")
        self.tree.heading('format', text="原始格式")
        self.tree.heading('category', text="类型")
        
        self.tree.column('select', width=50, anchor='center')
        self.tree.column('filename', width=250, anchor='w')
        self.tree.column('size', width=100, anchor='center')
        self.tree.column('format', width=80, anchor='center')
        self.tree.column('category', width=100, anchor='center')
        
        scrollbar_y = ttk.Scrollbar(parent, orient='vertical', command=self.tree.yview)
        scrollbar_x = ttk.Scrollbar(parent, orient='horizontal', command=self.tree.xview)
        self.tree.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        
        self.tree.pack(side='left', fill='both', expand=True)
        scrollbar_y.pack(side='right', fill='y')
        
        self._create_context_menu()
    
    def _create_context_menu(self):
        self.context_menu = Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="删除此项", command=self.delete_context_item)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="打开文件所在文件夹", command=self.open_containing_folder)
    
    def _create_right_panel(self, parent: Frame):
        settings_label = Label(parent, text="转换设置", font=('Arial', 12, 'bold'))
        settings_label.pack(anchor='w', pady=(0, 10))
        
        format_frame = Frame(parent)
        format_frame.pack(fill='x', pady=(0, 15))
        
        Label(format_frame, text="目标格式:", font=('Arial', 10)).pack(anchor='w')
        self.target_format_var = StringVar(value="-- 请先选择文件 --")
        self.format_combo = ttk.Combobox(format_frame, textvariable=self.target_format_var, state='readonly')
        self.format_combo.pack(fill='x', pady=(5, 0))
        self.format_combo['values'] = ["-- 请先选择文件 --"]
        
        output_frame = Frame(parent)
        output_frame.pack(fill='x', pady=(0, 15))
        
        Label(output_frame, text="输出文件夹:", font=('Arial', 10)).pack(anchor='w')
        
        output_path_frame = Frame(output_frame)
        output_path_frame.pack(fill='x', pady=(5, 0))
        
        self.output_path_var = StringVar(value="")
        self.output_entry = Entry(output_path_frame, textvariable=self.output_path_var, state='readonly')
        self.output_entry.pack(side='left', fill='x', expand=True)
        
        Button(output_path_frame, text="浏览...", command=self.browse_output_folder, width=6).pack(side='left', padx=(5, 0))
        
        options_frame = Frame(parent)
        options_frame.pack(fill='x', pady=(0, 15))
        
        self.overwrite_var = BooleanVar(value=False)
        ttk.Checkbutton(options_frame, text="覆盖已存在文件", variable=self.overwrite_var).pack(anchor='w')
        
        self.same_folder_var = BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="输出到源文件所在文件夹", variable=self.same_folder_var, command=self._toggle_output_option).pack(anchor='w', pady=(5, 0))
        
        self.image_options_frame = LabelFrame(parent, text="图片选项", padx=10, pady=10)
        self.image_options_frame.pack(fill='x', pady=(0, 15))
        
        compression_frame = Frame(self.image_options_frame)
        compression_frame.pack(fill='x', pady=(0, 10))
        
        Label(compression_frame, text="压缩设置", font=('Arial', 9, 'bold')).pack(anchor='w')
        
        quality_frame = Frame(compression_frame)
        quality_frame.pack(fill='x', pady=(5, 0))
        
        Label(quality_frame, text="JPG/WEBP 质量:").pack(anchor='w')
        quality_scale_frame = Frame(quality_frame)
        quality_scale_frame.pack(fill='x', pady=(2, 0))
        
        self.quality_label = Label(quality_scale_frame, text="90", width=4, anchor='e')
        self.quality_label.pack(side='right')
        
        self.quality_scale = ttk.Scale(quality_scale_frame, from_=1, to=100, orient='horizontal', 
                                         variable=self.image_quality_var, command=self._on_quality_change)
        self.quality_scale.pack(side='left', fill='x', expand=True)
        
        png_frame = Frame(compression_frame)
        png_frame.pack(fill='x', pady=(5, 0))
        
        Label(png_frame, text="PNG 压缩等级:").pack(anchor='w')
        png_scale_frame = Frame(png_frame)
        png_scale_frame.pack(fill='x', pady=(2, 0))
        
        self.png_label = Label(png_scale_frame, text="6", width=4, anchor='e')
        self.png_label.pack(side='right')
        
        self.png_scale = ttk.Scale(png_scale_frame, from_=0, to=9, orient='horizontal',
                                     variable=self.png_compression_var, command=self._on_png_compression_change)
        self.png_scale.pack(side='left', fill='x', expand=True)
        
        scale_frame = Frame(self.image_options_frame)
        scale_frame.pack(fill='x')
        
        Label(scale_frame, text="缩放设置", font=('Arial', 9, 'bold')).pack(anchor='w')
        
        scale_mode_frame = Frame(scale_frame)
        scale_mode_frame.pack(fill='x', pady=(5, 0))
        
        ttk.Radiobutton(scale_mode_frame, text="不缩放", value='none', 
                        variable=self.scale_mode_var, command=self._on_scale_mode_change).pack(anchor='w')
        
        ttk.Radiobutton(scale_mode_frame, text="按百分比缩放", value='percent',
                        variable=self.scale_mode_var, command=self._on_scale_mode_change).pack(anchor='w')
        
        self.percent_frame = Frame(scale_mode_frame)
        self.percent_frame.pack(fill='x', padx=(20, 0), pady=(2, 0))
        
        self.percent_label = Label(self.percent_frame, text="缩放比例:")
        self.percent_label.pack(side='left')
        
        self.percent_entry = ttk.Spinbox(self.percent_frame, from_=10, to=200, width=8, 
                                           textvariable=self.scale_percent_var)
        self.percent_entry.pack(side='left', padx=(5, 0))
        
        Label(self.percent_frame, text="%").pack(side='left', padx=(2, 0))
        
        ttk.Radiobutton(scale_mode_frame, text="指定最大宽高（保持比例）", value='max_size',
                        variable=self.scale_mode_var, command=self._on_scale_mode_change).pack(anchor='w', pady=(5, 0))
        
        self.max_size_frame = Frame(scale_mode_frame)
        self.max_size_frame.pack(fill='x', padx=(20, 0), pady=(2, 0))
        
        Label(self.max_size_frame, text="最大宽度:").pack(side='left')
        self.max_width_entry = ttk.Spinbox(self.max_size_frame, from_=100, to=9999, width=8,
                                             textvariable=self.max_width_var)
        self.max_width_entry.pack(side='left', padx=(5, 5))
        
        Label(self.max_size_frame, text="最大高度:").pack(side='left', padx=(10, 0))
        self.max_height_entry = ttk.Spinbox(self.max_size_frame, from_=100, to=9999, width=8,
                                              textvariable=self.max_height_var)
        self.max_height_entry.pack(side='left', padx=(5, 0))
        
        self._on_scale_mode_change()
        self.image_options_frame.pack_forget()
        
        self.stats_frame = LabelFrame(parent, text="文件统计", padx=10, pady=10)
        self.stats_frame.pack(fill='x', pady=(0, 15))
        
        self.total_files_var = IntVar(value=0)
        self.image_files_var = IntVar(value=0)
        self.table_files_var = IntVar(value=0)
        self.markdown_files_var = IntVar(value=0)
        
        Label(self.stats_frame, text=f"总文件数: ").grid(row=0, column=0, sticky='w')
        Label(self.stats_frame, textvariable=self.total_files_var).grid(row=0, column=1, sticky='w')
        
        Label(self.stats_frame, text=f"图片文件: ").grid(row=1, column=0, sticky='w')
        Label(self.stats_frame, textvariable=self.image_files_var).grid(row=1, column=1, sticky='w')
        
        Label(self.stats_frame, text=f"表格文件: ").grid(row=2, column=0, sticky='w')
        Label(self.stats_frame, textvariable=self.table_files_var).grid(row=2, column=1, sticky='w')
        
        Label(self.stats_frame, text=f"Markdown: ").grid(row=3, column=0, sticky='w')
        Label(self.stats_frame, textvariable=self.markdown_files_var).grid(row=3, column=1, sticky='w')
        
        log_frame = LabelFrame(parent, text="转换日志", padx=5, pady=5)
        log_frame.pack(fill='both', expand=True)
        
        self.log_text = ScrolledText(log_frame, height=10, width=30, state='disabled', font=('Consolas', 9))
        self.log_text.pack(fill='both', expand=True)
    
    def _create_bottom_panel(self):
        bottom_frame = Frame(self.root)
        bottom_frame.pack(fill='x', padx=10, pady=(0, 10))
        
        progress_frame = Frame(bottom_frame)
        progress_frame.pack(fill='x', pady=(0, 10))
        
        self.progress_var = IntVar(value=0)
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100, mode='determinate')
        self.progress_bar.pack(side='left', fill='x', expand=True)
        
        self.progress_label = Label(progress_frame, text="0/0", width=10, anchor='e')
        self.progress_label.pack(side='left', padx=(10, 0))
        
        status_frame = Frame(bottom_frame)
        status_frame.pack(fill='x')
        
        self.status_var = StringVar(value="就绪")
        Label(status_frame, textvariable=self.status_var, anchor='w').pack(side='left', fill='x', expand=True)
        
        self.start_button = Button(status_frame, text="开始转换", command=self.start_conversion, width=12, bg='#4CAF50', fg='white', font=('Arial', 10, 'bold'))
        self.start_button.pack(side='right')
    
    def _bind_events(self):
        self.tree.bind('<Button-3>', self._show_context_menu)
        self.tree.bind('<Button-1>', self._on_tree_click)
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
        self.format_combo.bind('<<ComboboxSelected>>', self._on_format_change)
    
    def _toggle_output_option(self):
        if self.same_folder_var.get():
            self.output_entry.config(state='disabled')
        else:
            self.output_entry.config(state='normal')
    
    def _on_quality_change(self, value):
        self.quality_label.config(text=str(int(float(value))))
    
    def _on_png_compression_change(self, value):
        self.png_label.config(text=str(int(float(value))))
    
    def _on_scale_mode_change(self):
        mode = self.scale_mode_var.get()
        if mode == 'none':
            self.percent_frame.pack_forget()
            self.max_size_frame.pack_forget()
        elif mode == 'percent':
            self.percent_frame.pack(fill='x', padx=(20, 0), pady=(2, 0))
            self.max_size_frame.pack_forget()
        elif mode == 'max_size':
            self.percent_frame.pack_forget()
            self.max_size_frame.pack(fill='x', padx=(20, 0), pady=(2, 0))
    
    def _on_format_change(self, event):
        selected_format = self.target_format_var.get()
        if '图片' in selected_format and selected_format not in ["-- 请先选择文件 --", "-- 无可用格式 --"]:
            self.image_options_frame.pack(fill='x', pady=(0, 15), before=self.stats_frame)
        else:
            self.image_options_frame.pack_forget()
    
    def _on_tree_click(self, event):
        region = self.tree.identify('region', event.x, event.y)
        if region == 'cell':
            column = self.tree.identify_column(event.x)
            if column == '#1':
                item = self.tree.identify_row(event.y)
                if item:
                    idx = self.tree.index(item)
                    if idx in self.check_vars:
                        self.check_vars[idx].set(not self.check_vars[idx].get())
                        self._update_tree_checkbox(idx)
    
    def _show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)
    
    def delete_context_item(self):
        selected = self.tree.selection()
        if not selected:
            return
        
        indices_to_delete = []
        for item in selected:
            idx = self.tree.index(item)
            indices_to_delete.append(idx)
        
        indices_to_delete.sort(reverse=True)
        
        for idx in indices_to_delete:
            if idx < len(self.files):
                self.files.pop(idx)
            if idx in self.check_vars:
                del self.check_vars[idx]
            self.tree.delete(self.tree.get_children()[idx])
        
        new_check_vars = {}
        new_idx = 0
        for old_idx in sorted(self.check_vars.keys()):
            new_check_vars[new_idx] = self.check_vars[old_idx]
            new_idx += 1
        self.check_vars = new_check_vars
        
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        category_names = {
            'image': '图片',
            'table': '表格',
            'markdown': 'Markdown'
        }
        
        for idx, file_info in enumerate(self.files):
            self.tree.insert('', 'end', values=(
                '✓' if self.check_vars[idx].get() else '',
                file_info['name'],
                get_file_size(file_info['size']),
                file_info['format'],
                category_names.get(file_info['category'], file_info['category'])
            ))
        
        self._update_stats()
        self._update_format_options()
    
    def open_containing_folder(self):
        selected = self.tree.selection()
        if selected:
            idx = self.tree.index(selected[0])
            if idx < len(self.files):
                file_path = Path(self.files[idx]['path'])
                os.startfile(str(file_path.parent))
    
    def add_files(self):
        filetypes = [
            ("所有支持的文件", "*.png *.jpg *.jpeg *.webp *.bmp *.csv *.xlsx *.json *.md *.markdown"),
            ("图片文件", "*.png *.jpg *.jpeg *.webp *.bmp"),
            ("表格文件", "*.csv *.xlsx *.json"),
            ("Markdown文件", "*.md *.markdown"),
            ("所有文件", "*.*")
        ]
        
        paths = filedialog.askopenfilenames(title="选择文件", filetypes=filetypes)
        if paths:
            for path in paths:
                self._add_file(path)
    
    def add_folder(self):
        folder_path = filedialog.askdirectory(title="选择文件夹")
        if folder_path:
            folder = Path(folder_path)
            for root_dir, dirs, files in os.walk(folder):
                for filename in files:
                    file_path = os.path.join(root_dir, filename)
                    self._add_file(file_path)
    
    def _add_file(self, file_path: str):
        file_path = str(Path(file_path))
        
        for existing in self.files:
            if existing['path'] == file_path:
                return
        
        category = get_file_category(file_path)
        if category == 'unknown':
            return
        
        file_stat = os.stat(file_path)
        file_size = file_stat.st_size
        ext = Path(file_path).suffix.lower().lstrip('.')
        
        file_info = {
            'path': file_path,
            'name': Path(file_path).name,
            'size': file_size,
            'format': ext.upper(),
            'category': category
        }
        
        self.files.append(file_info)
        idx = len(self.files) - 1
        
        self.check_vars[idx] = BooleanVar(value=True)
        
        category_names = {
            'image': '图片',
            'table': '表格',
            'markdown': 'Markdown'
        }
        
        self.tree.insert('', 'end', values=(
            '✓' if self.check_vars[idx].get() else '',
            file_info['name'],
            get_file_size(file_size),
            file_info['format'],
            category_names.get(category, category)
        ))
        
        self._update_stats()
        self._update_format_options()
    
    def _update_tree_checkbox(self, idx: int):
        item = self.tree.get_children()[idx]
        current_values = list(self.tree.item(item, 'values'))
        current_values[0] = '✓' if self.check_vars[idx].get() else ''
        self.tree.item(item, values=current_values)
    
    def _update_stats(self):
        self.total_files_var.set(len(self.files))
        
        image_count = sum(1 for f in self.files if f['category'] == 'image')
        table_count = sum(1 for f in self.files if f['category'] == 'table')
        markdown_count = sum(1 for f in self.files if f['category'] == 'markdown')
        
        self.image_files_var.set(image_count)
        self.table_files_var.set(table_count)
        self.markdown_files_var.set(markdown_count)
    
    def _update_format_options(self):
        categories = set(f['category'] for f in self.files)
        
        if not categories:
            self.format_combo['values'] = ["-- 请先选择文件 --"]
            self.target_format_var.set("-- 请先选择文件 --")
            self.format_combo.config(state='disabled')
            self.image_options_frame.pack_forget()
            return
        
        format_options = []
        
        if 'image' in categories:
            for fmt in image_converter.SUPPORTED_IMAGE_FORMATS:
                format_options.append(f"[图片] {fmt.upper()}")
        
        if 'table' in categories:
            for fmt in table_converter.SUPPORTED_TABLE_FORMATS:
                format_options.append(f"[表格] {fmt.upper()}")
        
        if 'markdown' in categories:
            format_options.append("[Markdown] HTML")
        
        if format_options:
            self.format_combo['values'] = format_options
            self.target_format_var.set(format_options[0])
            self.format_combo.config(state='readonly')
            
            selected_format = format_options[0]
            if '图片' in selected_format:
                self.image_options_frame.pack(fill='x', pady=(0, 15), before=self.stats_frame)
            else:
                self.image_options_frame.pack_forget()
        else:
            self.format_combo['values'] = ["-- 无可用格式 --"]
            self.target_format_var.set("-- 无可用格式 --")
            self.format_combo.config(state='disabled')
            self.image_options_frame.pack_forget()
    
    def browse_output_folder(self):
        folder_path = filedialog.askdirectory(title="选择输出文件夹")
        if folder_path:
            self.output_path_var.set(folder_path)
    
    def delete_selected(self):
        indices_to_delete = []
        for idx, var in self.check_vars.items():
            if var.get():
                indices_to_delete.append(idx)
        
        if not indices_to_delete:
            messagebox.showinfo("提示", "请先选择要删除的文件")
            return
        
        indices_to_delete.sort(reverse=True)
        
        for idx in indices_to_delete:
            self.files.pop(idx)
            del self.check_vars[idx]
        
        new_check_vars = {}
        new_idx = 0
        for old_idx in sorted(self.check_vars.keys()):
            new_check_vars[new_idx] = self.check_vars[old_idx]
            new_idx += 1
        self.check_vars = new_check_vars
        
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        category_names = {
            'image': '图片',
            'table': '表格',
            'markdown': 'Markdown'
        }
        
        for idx, file_info in enumerate(self.files):
            self.tree.insert('', 'end', values=(
                '✓' if self.check_vars[idx].get() else '',
                file_info['name'],
                get_file_size(file_info['size']),
                file_info['format'],
                category_names.get(file_info['category'], file_info['category'])
            ))
        
        self._update_stats()
        self._update_format_options()
    
    def clear_all(self):
        if not self.files:
            return
        
        if messagebox.askyesno("确认", "确定要清空所有文件吗？"):
            self.files = []
            self.check_vars = {}
            
            for item in self.tree.get_children():
                self.tree.delete(item)
            
            self._update_stats()
            self._update_format_options()
            self._clear_log()
    
    def _clear_log(self):
        self.log_text.config(state='normal')
        self.log_text.delete(1.0, 'end')
        self.log_text.config(state='disabled')
    
    def _log(self, message: str, level: str = "info"):
        self.log_text.config(state='normal')
        
        timestamp = ""
        now = datetime.datetime.now()
        timestamp = now.strftime("%H:%M:%S")
        
        if level == "error":
            self.log_text.insert('end', f"[{timestamp}] [错误] {message}\n")
        elif level == "success":
            self.log_text.insert('end', f"[{timestamp}] [成功] {message}\n")
        else:
            self.log_text.insert('end', f"[{timestamp}] {message}\n")
        
        self.log_text.see('end')
        self.log_text.config(state='disabled')
    
    def start_conversion(self):
        try:
            if self.is_converting:
                messagebox.showinfo("提示", "转换正在进行中...")
                return
            
            if not self.files:
                messagebox.showwarning("警告", "请先添加要转换的文件")
                return
            
            selected_files = []
            for idx, file_info in enumerate(self.files):
                var = self.check_vars.get(idx)
                if var is not None and var.get():
                    selected_files.append(file_info)
            
            if not selected_files:
                messagebox.showwarning("警告", "请先选择要转换的文件")
                return
            
            selected_format = self.target_format_var.get()
            if selected_format in ["-- 请先选择文件 --", "-- 无可用格式 --"]:
                messagebox.showwarning("警告", "请选择目标格式")
                return
            
            if not self.same_folder_var.get() and not self.output_path_var.get():
                messagebox.showwarning("警告", "请选择输出文件夹")
                return
            
            if '] ' in selected_format:
                target_format = selected_format.split('] ')[1].lower()
            else:
                messagebox.showerror("错误", f"无法解析目标格式: {selected_format}")
                return
            
            if target_format == 'jpeg':
                target_format = 'jpg'
            
            if '图片' in selected_format:
                target_category = 'image'
            elif '表格' in selected_format:
                target_category = 'table'
            else:
                target_category = 'markdown'
                target_format = 'html'
            
            files_to_convert = []
            for file_info in selected_files:
                if file_info['category'] != target_category:
                    continue
                
                source_ext = file_info['format'].lower()
                if source_ext == 'jpeg':
                    source_ext = 'jpg'
                
                if target_category == 'image':
                    available = image_converter.get_available_target_formats(source_ext)
                elif target_category == 'table':
                    available = table_converter.get_available_target_formats(source_ext)
                else:
                    available = markdown_converter.get_available_target_formats(source_ext)
                
                if target_format in available:
                    files_to_convert.append(file_info)
            
            if not files_to_convert:
                messagebox.showwarning("警告", "没有符合条件的文件可以转换")
                return
            
            self._clear_log()
            self._log(f"开始转换，共 {len(files_to_convert)} 个文件...")
            
            same_folder = self.same_folder_var.get()
            output_path = self.output_path_var.get()
            overwrite = self.overwrite_var.get()
            
            image_options = {
                'quality': self.image_quality_var.get(),
                'png_compression': self.png_compression_var.get(),
                'scale_mode': self.scale_mode_var.get(),
                'scale_percent': self.scale_percent_var.get(),
                'max_width': self.max_width_var.get(),
                'max_height': self.max_height_var.get()
            }
            
            self.is_converting = True
            self.start_button.config(state='disabled', text="转换中...")
            self.progress_var.set(0)
            
            thread = threading.Thread(
                target=self._convert_worker,
                args=(files_to_convert, target_format, target_category, same_folder, output_path, overwrite, image_options),
                daemon=True
            )
            thread.start()
        
        except Exception as e:
            messagebox.showerror("错误", f"转换启动失败: {str(e)}")
            self._log(f"错误: {str(e)}", "error")
    
    def _convert_worker(self, files: list, target_format: str, target_category: str, 
                        same_folder: bool, output_path: str, overwrite: bool, image_options: dict = None):
        total = len(files)
        success_count = 0
        failed_count = 0
        failed_files = []
        
        if image_options is None:
            image_options = {
                'quality': 90,
                'png_compression': 6,
                'scale_mode': 'none',
                'scale_percent': 100,
                'max_width': 1920,
                'max_height': 1080
            }
        
        for idx, file_info in enumerate(files):
            source_path = file_info['path']
            source_name = file_info['name']
            
            try:
                if same_folder:
                    output_dir = Path(source_path).parent
                else:
                    output_dir = Path(output_path)
                
                output_filename = f"{Path(source_name).stem}.{target_format}"
                target_path = str(output_dir / output_filename)
                
                if not overwrite and Path(target_path).exists():
                    failed_count += 1
                    failed_files.append({
                        'file': source_name,
                        'reason': '目标文件已存在'
                    })
                    self.root.after(0, lambda p=source_name: self.status_var.set(f"跳过: {p}"))
                    self.root.after(0, lambda p=source_name: self._log(f"跳过 {p}: 目标文件已存在", "error"))
                    continue
                
                self.root.after(0, lambda p=source_name: self.status_var.set(f"正在处理: {p}"))
                self.root.after(0, lambda p=source_name: self._log(f"正在处理: {p}"))
                
                if target_category == 'image':
                    success, message = image_converter.convert_image(
                        source_path, target_path, target_format,
                        quality=image_options['quality'],
                        png_compression=image_options['png_compression'],
                        scale_mode=image_options['scale_mode'],
                        scale_percent=image_options['scale_percent'],
                        max_width=image_options['max_width'],
                        max_height=image_options['max_height']
                    )
                elif target_category == 'table':
                    success, message = table_converter.convert_table(source_path, target_path, target_format)
                else:
                    success, message = markdown_converter.convert_markdown_to_html(source_path, target_path)
                
                if success:
                    success_count += 1
                    self.root.after(0, lambda p=source_name, m=message: self._log(f"{p}: {m}", "success"))
                else:
                    failed_count += 1
                    failed_files.append({
                        'file': source_name,
                        'reason': message
                    })
                    self.root.after(0, lambda p=source_name, m=message: self._log(f"{p}: {m}", "error"))
            
            except Exception as e:
                failed_count += 1
                failed_files.append({
                    'file': source_name,
                    'reason': str(e)
                })
                self.root.after(0, lambda p=source_name, e=str(e): self._log(f"{p}: 异常 - {e}", "error"))
            
            progress = int((idx + 1) / total * 100)
            self.root.after(0, lambda p=progress, c=idx+1, t=total: self._update_progress(p, c, t))
        
        self.root.after(0, lambda: self._conversion_complete(success_count, failed_count, failed_files))
    
    def _update_progress(self, progress: int, current: int, total: int):
        self.progress_var.set(progress)
        self.progress_label.config(text=f"{current}/{total}")
    
    def _conversion_complete(self, success_count: int, failed_count: int, failed_files: list):
        self.is_converting = False
        self.start_button.config(state='normal', text="开始转换")
        self.status_var.set("转换完成")
        
        self._log("")
        self._log("=" * 40)
        self._log(f"转换完成！成功: {success_count}, 失败: {failed_count}")
        
        if failed_files:
            self._log("\n失败的文件:")
            for item in failed_files:
                self._log(f"  - {item['file']}: {item['reason']}", "error")
        
        result_msg = f"转换完成！\n\n成功: {success_count} 个\n失败: {failed_count} 个"
        
        if failed_files:
            result_msg += "\n\n失败的文件:\n"
            for item in failed_files[:10]:
                result_msg += f"\n- {item['file']}: {item['reason']}"
            if len(failed_files) > 10:
                result_msg += f"\n... 还有 {len(failed_files) - 10} 个"
        
        if failed_count > 0:
            messagebox.showwarning("转换完成", result_msg)
        else:
            messagebox.showinfo("转换完成", result_msg)
    
    def _on_closing(self):
        if self.is_converting:
            if messagebox.askyesno("确认", "转换正在进行中，确定要退出吗？"):
                self.root.destroy()
        else:
            self.root.destroy()
    
    def show_about(self):
        messagebox.showinfo(
            "关于",
            "文件格式批量转换工具 v1.0\n\n"
            "支持的转换类型:\n"
            "- 图片互转: PNG, JPG, WEBP, BMP\n"
            "- 表格互转: CSV, XLSX, JSON\n"
            "- Markdown 转 HTML\n\n"
            "使用 Python + Tkinter 开发"
        )


def main():
    root = Tk()
    app = FileConverterApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
