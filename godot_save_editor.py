import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import os
import yaml

from godot_io import load_dat_file, save_dat_file
from godot_types_yaml import Float32, Float64
from gladiator_data import STAT_KEYS, SPECIES_BONUS_MAP, CLASS_BONUS_MAP, BLUEPRINTS, RUNES, ALL_SKILLS_LIST, GEAR_DB

# ===================================================================================
# UTILS
# ===================================================================================

def get_safe_val(data):
    """Extracts value from Godot typed dictionary if necessary."""
    if isinstance(data, dict) and 'val' in data:
        return data['val']
    return data

def set_safe_val(target_dict, key, new_value):
    """Safely sets a value, preserving type wrappers if they exist."""
    if key not in target_dict:
        target_dict[key] = new_value
        return

    existing = target_dict[key]
    
    # Check for Float32/Float64 wrappers
    if isinstance(existing, Float32):
        target_dict[key] = Float32(new_value)
    elif isinstance(existing, Float64):
        target_dict[key] = Float64(new_value)
    # Check for Godot typed dict wrappers (e.g. Vector2, Color)
    elif isinstance(existing, dict) and 'val' in existing:
        target_dict[key]['val'] = new_value
    else:
        # Fallback
        target_dict[key] = new_value

def parse_bonus_string(bonus_str):
    """Parses 'Strength +5' into ('Strength', 5)."""
    try:
        parts = bonus_str.split('+')
        if len(parts) == 2:
            return parts[0].strip(), int(parts[1].strip())
    except: pass
    return None, 0

# ===================================================================================
# GUI COMPONENTS
# ===================================================================================

class CreateToolTip(object):
    def __init__(self, widget, text='widget info'):
        self.waittime = 300     # Delay in ms
        self.wraplength = 300   # Max width in pixels
        self.widget = widget
        self.text = text
        self.widget.bind("<Enter>", self.enter)
        self.widget.bind("<Leave>", self.leave)
        self.widget.bind("<ButtonPress>", self.leave)
        self.id = None
        self.tw = None

    def enter(self, event=None):
        self.schedule()

    def leave(self, event=None):
        self.unschedule()
        self.hidetip()

    def schedule(self):
        self.unschedule()
        self.id = self.widget.after(self.waittime, self.showtip)

    def unschedule(self):
        id = getattr(self, "id", None)
        if id:
            self.widget.after_cancel(id)
            self.id = None

    def showtip(self, event=None):
        if not self.text: return
        x = self.widget.winfo_pointerx() + 20
        y = self.widget.winfo_pointery() + 20
        self.tw = tk.Toplevel(self.widget)
        self.tw.wm_overrideredirect(True)
        self.tw.wm_geometry("+%d+%d" % (x, y))
        label = tk.Label(self.tw, text=self.text, justify='left',
                       background="#ffffe0", relief='solid', borderwidth=1,
                       wraplength = self.wraplength,
                       font=("tahoma", "9", "normal"))
        label.pack(ipadx=1)

    def hidetip(self):
        tw = self.tw
        self.tw = None
        if tw: tw.destroy()

class StatAllocatorWindow(tk.Toplevel):
    def __init__(self, parent, data, on_confirm=None):
        super().__init__(parent)
        self.title("Stat Allocator")
        self.geometry("420x550")
        self.grab_set()
        self.data = data
        self.on_confirm = on_confirm
        self.gladiator = self.data.get('gladiatorData', {})
        
        self.previous_values = {}
        for s in STAT_KEYS:
            self.previous_values[s] = get_safe_val(self.gladiator.get(f"base{s}", 0))
            
        self.level = get_safe_val(self.gladiator.get('characterLevel', 1))
        self.total_points = 5 + (self.level - 1) * 2
        self.minimums = {k: 1 for k in STAT_KEYS}
        self.current_values = {k: 1 for k in STAT_KEYS}

        sp_num = get_safe_val(self.gladiator.get('speciesNum', 1))
        for bonus in SPECIES_BONUS_MAP.get(sp_num, []):
            if bonus in self.minimums:
                self.minimums[bonus] += 2
                self.current_values[bonus] += 2
        
        cls_name = self.gladiator.get('characterClassName', "").upper()
        for bonus in CLASS_BONUS_MAP.get(cls_name, []):
            if bonus in self.minimums:
                self.minimums[bonus] += 2
                self.current_values[bonus] += 2
                
        self.spent_points = 0
        self.repeat_job = None # Timer job ID

        ttk.Label(self, text=f"Level {self.level} Re-Spec", font=("Helvetica", 12, "bold")).pack(pady=10)
        # Updated instructions
        ttk.Label(self, text="(Hold Shift for +/- 10. Click & Hold to repeat.)", font=("Helvetica", 8, "italic")).pack(pady=0)
        
        self.lbl_points = ttk.Label(self, text=f"Points Remaining: {self.total_points}", foreground="blue", font=("Helvetica", 11))
        self.lbl_points.pack(pady=5)
        
        self.stats_frame = ttk.Frame(self)
        self.stats_frame.pack(pady=10, padx=10, fill=tk.BOTH)
        
        self.stat_lbls = {}
        
        h_row = ttk.Frame(self.stats_frame)
        h_row.pack(fill=tk.X, pady=5)
        ttk.Label(h_row, text="Stat", width=10, font=("Arial", 8, "bold")).pack(side=tk.LEFT)
        ttk.Label(h_row, text="Prev", width=5, font=("Arial", 8, "bold")).pack(side=tk.LEFT)
        ttk.Label(h_row, text="Edit", width=15, font=("Arial", 8, "bold")).pack(side=tk.LEFT, padx=10)

        for stat in STAT_KEYS:
            row = ttk.Frame(self.stats_frame)
            row.pack(fill=tk.X, pady=2)
            
            ttk.Label(row, text=f"{stat}:", width=10).pack(side=tk.LEFT)
            prev_val = self.previous_values[stat]
            ttk.Label(row, text=str(prev_val), width=5, foreground="gray").pack(side=tk.LEFT)
            
            # MINUS BUTTON
            btn_minus = ttk.Button(row, text="-", width=3)
            btn_minus.pack(side=tk.LEFT)
            # Bind press and release for auto-repeat
            btn_minus.bind("<ButtonPress-1>", lambda event, s=stat: self.start_repeat(event, s, -1))
            btn_minus.bind("<ButtonRelease-1>", self.stop_repeat)
            
            val_lbl = ttk.Label(row, text=str(self.current_values[stat]), width=5, anchor="center", font=("Arial", 10, "bold"))
            val_lbl.pack(side=tk.LEFT, padx=5)
            self.stat_lbls[stat] = val_lbl
            
            # PLUS BUTTON
            btn_plus = ttk.Button(row, text="+", width=3)
            btn_plus.pack(side=tk.LEFT)
            # Bind press and release for auto-repeat
            btn_plus.bind("<ButtonPress-1>", lambda event, s=stat: self.start_repeat(event, s, 1))
            btn_plus.bind("<ButtonRelease-1>", self.stop_repeat)
            
            min_lbl = ttk.Label(row, text=f"(Min: {self.minimums[stat]})", foreground="gray", font=("Arial", 8))
            min_lbl.pack(side=tk.LEFT, padx=5)
            
        self.btn_confirm = ttk.Button(self, text="Confirm & Apply", command=self.confirm_changes, state=tk.DISABLED)
        self.btn_confirm.pack(pady=20, fill=tk.X, padx=20)
        
        self.update_ui()

    def start_repeat(self, event, stat, direction):
        self.stop_repeat() # Clear any existing job
        self.repeat_action(event, stat, direction)
        # Start with a slightly longer delay before rapid firing (500ms)
        self.repeat_job = self.after(500, lambda: self.repeat_loop(event, stat, direction))

    def repeat_loop(self, event, stat, direction):
        self.repeat_action(event, stat, direction)
        # Continue firing rapidly (50ms)
        self.repeat_job = self.after(50, lambda: self.repeat_loop(event, stat, direction))

    def stop_repeat(self, event=None):
        if self.repeat_job:
            self.after_cancel(self.repeat_job)
            self.repeat_job = None

    def repeat_action(self, event, stat, direction):
        # Check for Shift key (0x0001 or state 4 depending on OS/NumLock)
        step = 10 if (event.state & 0x0001) or (event.state & 4) else 1
        self.modify_stat(stat, step * direction)

    def modify_stat(self, stat, amount):
        current = self.current_values[stat]
        minimum = self.minimums[stat]
        remaining_points = self.total_points - self.spent_points
        
        if amount > 0 and amount > remaining_points: amount = remaining_points
        if amount < 0 and current + amount < minimum: amount = minimum - current
        if amount == 0: return

        self.current_values[stat] += amount
        self.spent_points += amount
        self.update_ui()

    def update_ui(self):
        remaining = self.total_points - self.spent_points
        self.lbl_points.config(text=f"Points Remaining: {remaining}")
        
        if remaining == 0:
            self.lbl_points.config(foreground="green")
            self.btn_confirm.config(state=tk.NORMAL)
        else:
            self.lbl_points.config(foreground="red")
            self.btn_confirm.config(state=tk.DISABLED)
            
        for stat in STAT_KEYS:
            self.stat_lbls[stat].config(text=str(self.current_values[stat]))

    def confirm_changes(self):
        if self.on_confirm:
            self.on_confirm(self.current_values)
        self.destroy()

class ItemSelectorWindow(tk.Toplevel):
    def __init__(self, parent, available_items, slot_name, callback):
        super().__init__(parent)
        self.title(f"Equip {slot_name}")
        self.geometry("600x600")
        self.callback = callback
        
        ttk.Label(self, text=f"Select item for {slot_name}:", font=("Arial", 10, "bold")).pack(pady=10)
        
        # Revert to Listbox
        self.listbox = tk.Listbox(self, height=20, exportselection=False, font=("Consolas", 9))
        self.listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        self.listbox.bind('<<ListboxSelect>>', self.on_list_select)

        self.items = available_items
        for key, item, name in available_items:
            lvl = item.get('itemLevel', 1)
            rarity = item.get('itemRarity', 'common')
            align = item.get('alignmentValue', 0)
            p = BLUEPRINTS.get(item.get('itemPrefix', 0), 'None')
            s = BLUEPRINTS.get(item.get('itemSuffix', 0), 'None')
            r = RUNES.get(item.get('runeID', 0), 'None')
            
            extra = []
            if align != 0: extra.append(f"Align:{align}")
            if p != 'None': extra.append(f"P:{p}")
            if s != 'None': extra.append(f"S:{s}")
            if r != 'None': extra.append(f"R:{r}")
            
            extra_str = f" | {', '.join(extra)}" if extra else ""
            
            is_equipped = item.get('itemEquipped', False)
            equipped_marker = "[E] " if is_equipped else ""
            
            txt = f"{equipped_marker}[{lvl} {rarity}] {name}{extra_str}"
            
            self.listbox.insert(tk.END, txt)
            if is_equipped:
                self.listbox.itemconfig(tk.END, foreground='blue')

        self.lbl_detail = ttk.Label(self, text="Select an item to view details", foreground="blue", wraplength=450, justify=tk.LEFT)
        self.lbl_detail.pack(fill=tk.X, padx=10, pady=5)
        
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill=tk.X, pady=10, padx=10)
        ttk.Button(btn_frame, text="Equip Selected", command=self.on_select).pack(side=tk.LEFT, expand=True)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(side=tk.RIGHT, expand=True)

    def on_list_select(self, event):
        sel_idx = self.listbox.curselection()
        if not sel_idx: return
        idx = int(sel_idx[0])
        
        key, item, name = self.items[idx]
        
        item_id = item.get('ID', 0)
        p = BLUEPRINTS.get(item.get('itemPrefix', 0), 'None')
        s = BLUEPRINTS.get(item.get('itemSuffix', 0), 'None')
        r = RUNES.get(item.get('runeID', 0), 'None')
        align = item.get('alignmentValue', 0)
        
        info = f"ID: {item_id}\nName: {name}\nPrefix: {p}\nSuffix: {s}\nRune: {r}\nAlignment: {align}"
        self.lbl_detail.config(text=info)

    def on_select(self):
        sel_idx = self.listbox.curselection()
        if not sel_idx: return
        idx = int(sel_idx[0])
        self.callback(self.items[idx][0])
        self.destroy()

class GladiatorEditorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Gladiator Save Editor (YAML Edition)")
        self.root.geometry("1500x900")
        self.data = None
        self.mode = 1
        self.current_file_path = None
        self.craft_align_var = tk.BooleanVar(value=True)

        # --- Header ---
        self.header_frame = ttk.Frame(root, padding="10")
        self.header_frame.pack(fill=tk.X)
        self.lbl_status = ttk.Label(self.header_frame, text="No file loaded", foreground="red", font=("Helvetica", 10, "bold"))
        self.lbl_status.pack(side=tk.LEFT)
        self.btn_load = ttk.Button(self.header_frame, text="📂 Load .dat File", command=self.load_file)
        self.btn_load.pack(side=tk.RIGHT)
        ttk.Separator(root, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=10, pady=5)

        # --- Main Content ---
        self.paned_main = tk.PanedWindow(root, orient=tk.HORIZONTAL)
        self.paned_main.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.left_frame = ttk.Frame(self.paned_main, width=300)
        self.paned_main.add(self.left_frame, minsize=300)
        
        self.middle_frame = ttk.Frame(self.paned_main, width=500)
        self.paned_main.add(self.middle_frame, minsize=500)
        
        self.right_frame = ttk.Frame(self.paned_main, width=700)
        self.paned_main.add(self.right_frame, minsize=700)

        self.setup_cheats_panel()
        
        self.notebook = ttk.Notebook(self.middle_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        self.tab_stats = ttk.Frame(self.notebook, padding=10)
        self.tab_doll = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.tab_stats, text="Character Sheet")
        self.notebook.add(self.tab_doll, text="Equipped Gear")
        
        self.setup_stats_tab()
        self.setup_paper_doll()
        self.setup_persistent_inventory()

        # --- Footer ---
        self.log_text = tk.Text(root, height=5, state=tk.DISABLED, bg="#f0f0f0", font=("Consolas", 9))
        self.log_text.pack(fill=tk.X, padx=10, pady=(0,5))

        btn_frame = ttk.Frame(root)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)
        self.btn_save = ttk.Button(btn_frame, text="💾 Save / Pack .dat File", command=self.save_file, state=tk.DISABLED)
        self.btn_save.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        # CHANGED: Label to Open YAML
        self.btn_debug = ttk.Button(btn_frame, text="🐞 Open YAML", command=self.open_debug_yaml, state=tk.DISABLED, width=20)
        self.btn_debug.pack(side=tk.RIGHT)

    def repair_data(self):
        if not self.data: return
        inv = self.data.get('inventoryData', {})
        if inv is None: 
            self.data['inventoryData'] = {}
            return

        # 1. Scan current Max UID (to know where to start allocating new ones)
        current_max = 0
        valid_items = [] # List of (original_key_suffix, item_dict)
        
        for k, v in inv.items():
            if isinstance(v, dict) and 'ID' in v:
                # Extract numerical ID from key if possible
                key_id = -1
                if k.startswith("__i:"):
                    try: key_id = int(k.split(":")[1])
                    except: pass
                elif k.isdigit():
                    try: key_id = int(k)
                    except: pass
                
                valid_items.append((key_id, v))
                
                uid = v.get('uniqueItemID', 0)
                if uid > current_max: current_max = uid
        
        if not hasattr(self, 'max_unique_id') or current_max > self.max_unique_id:
            self.max_unique_id = current_max

        # 2. Rebuild Inventory with Correct Key Format
        new_inv = {}
        used_key_ids = set()
        
        # First pass: Keep existing valid keys
        items_needing_keys = []
        
        for key_id, item in valid_items:
            # Ensure UID is valid
            if item.get('uniqueItemID', 0) == 0:
                self.max_unique_id += 1
                item['uniqueItemID'] = self.max_unique_id
            
            if key_id >= 0 and key_id not in used_key_ids:
                # Preserve the ID!
                new_key = f"__i:{key_id}"
                new_inv[new_key] = item
                used_key_ids.add(key_id)
            else:
                # Key was invalid (e.g. "foo") or duplicate
                items_needing_keys.append(item)

        # Second pass: Assign new keys to items that lost theirs (or had conflicts)
        next_free_id = 0
        for item in items_needing_keys:
            while next_free_id in used_key_ids:
                next_free_id += 1
            
            new_key = f"__i:{next_free_id}"
            new_inv[new_key] = item
            used_key_ids.add(next_free_id)

        # 3. Apply
        self.data['inventoryData'] = new_inv
        self.log(f"Repaired structure: {len(new_inv)} items. Max UID: {self.max_unique_id}")

    def calculate_total_stats(self):
        if not self.data: return
        g = self.data.get('gladiatorData', {})
        
        # Start with base stats
        totals = {s: get_safe_val(g.get(f"base{s}", 0)) for s in STAT_KEYS}
        
        # Add Item Bonuses
        inv = self.data.get('inventoryData', {})
        for k, v in inv.items():
            if v.get('itemEquipped'):
                # Check Prefix
                p_id = v.get('itemPrefix', 0)
                if p_id in BLUEPRINTS:
                    stat, val = parse_bonus_string(BLUEPRINTS[p_id])
                    if stat in totals: totals[stat] += val
                
                # Check Suffix
                s_id = v.get('itemSuffix', 0)
                if s_id in BLUEPRINTS:
                    stat, val = parse_bonus_string(BLUEPRINTS[s_id])
                    if stat in totals: totals[stat] += val
        
        # Update Save Data & UI
        for stat, val in totals.items():
            set_safe_val(g, f"total{stat}", val)
            # Update UI Label if exists
            if f"total{stat}" in self.info_labels:
                self.info_labels[f"total{stat}"].config(text=str(val))

    def setup_cheats_panel(self):
        self.cheats_frame = ttk.LabelFrame(self.left_frame, text="Cheats & Mods", padding="10")
        self.cheats_frame.pack(fill=tk.BOTH, expand=True)
        
        g1 = ttk.Frame(self.cheats_frame)
        g1.pack(fill=tk.X, pady=5)
        ttk.Button(g1, text="Max Level (100)", command=self.cheat_max_level).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        ttk.Button(g1, text="Max Wealth", command=self.cheat_wealth).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        
        g2 = ttk.Frame(self.cheats_frame)
        g2.pack(fill=tk.X, pady=5)
        ttk.Button(g2, text="😇 Holy", command=lambda: self.cheat_alignment(True)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        ttk.Button(g2, text="😈 Unholy", command=lambda: self.cheat_alignment(False)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        ttk.Separator(self.cheats_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        self.btn_skills = ttk.Button(self.cheats_frame, text="📚 UNLOCK ALL SKILLS", command=self.cheat_unlock_skills, state=tk.DISABLED)
        self.btn_skills.pack(fill=tk.X, pady=5)

        ttk.Separator(self.cheats_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        stats_grp = ttk.LabelFrame(self.cheats_frame, text="Stat Allocator", padding="5")
        stats_grp.pack(fill=tk.X, pady=5)
        self.btn_allocator = ttk.Button(stats_grp, text="🛠 Re-Spec Stats", command=self.open_allocator, state=tk.DISABLED)
        self.btn_allocator.pack(fill=tk.X, pady=5)

        ttk.Separator(self.cheats_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        craft_opt_frame = ttk.LabelFrame(self.cheats_frame, text="Crafting Options", padding=5)
        craft_opt_frame.pack(fill=tk.X, pady=5)
        
        self.auto_equip_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(craft_opt_frame, text="Auto-Equip Created Item", variable=self.auto_equip_var).pack(anchor=tk.W, pady=(0,5))
        self.chk_align_craft = ttk.Checkbutton(craft_opt_frame, text="Align Item to Character", variable=self.craft_align_var)
        self.chk_align_craft.pack(anchor=tk.W, pady=(0,5))

        f_ench = ttk.Frame(craft_opt_frame)
        f_ench.pack(fill=tk.X)
        
        bp_values = [f"{k}: {v}" for k, v in BLUEPRINTS.items()]
        rune_values = [f"{k}: {v}" for k, v in RUNES.items()]
        
        ttk.Label(f_ench, text="Prefix:").grid(row=0, column=0, sticky=tk.W)
        self.cb_craft_prefix = ttk.Combobox(f_ench, values=bp_values, state="readonly", height=10)
        self.cb_craft_prefix.grid(row=0, column=1, sticky="ew", padx=5, pady=2)
        if bp_values: self.cb_craft_prefix.current(0)
        
        ttk.Label(f_ench, text="Suffix:").grid(row=1, column=0, sticky=tk.W)
        self.cb_craft_suffix = ttk.Combobox(f_ench, values=bp_values, state="readonly", height=10)
        self.cb_craft_suffix.grid(row=1, column=1, sticky="ew", padx=5, pady=2)
        if bp_values: self.cb_craft_suffix.current(0)
        
        ttk.Label(f_ench, text="Rune:").grid(row=2, column=0, sticky=tk.W)
        self.cb_craft_rune = ttk.Combobox(f_ench, values=rune_values, state="readonly", height=10)
        self.cb_craft_rune.grid(row=2, column=1, sticky="ew", padx=5, pady=2)
        if rune_values: self.cb_craft_rune.current(0)
        f_ench.columnconfigure(1, weight=1)

        self.armor_map = {}
        self.weapon_map = {}
        for k, v in GEAR_DB.items():
            display = f"{v['name']} (ID: {k})"
            if v['slot'] == 'Weapon':
                self.weapon_map[display] = k
            else:
                self.armor_map[display] = k

        arm_grp = ttk.LabelFrame(self.cheats_frame, text="Spawn Armor / Shield", padding=5)
        arm_grp.pack(fill=tk.X, pady=5)
        self.cb_spawn_armor = ttk.Combobox(arm_grp, state="readonly", values=list(self.armor_map.keys()))
        if self.cb_spawn_armor['values']: self.cb_spawn_armor.current(0)
        self.cb_spawn_armor.pack(fill=tk.X)
        ttk.Button(arm_grp, text="Craft Armor", command=lambda: self.craft_item(self.cb_spawn_armor, self.armor_map)).pack(fill=tk.X, pady=2)

        wep_grp = ttk.LabelFrame(self.cheats_frame, text="Spawn Weapon", padding=5)
        wep_grp.pack(fill=tk.X, pady=5)
        self.cb_spawn_wep = ttk.Combobox(wep_grp, state="readonly", values=list(self.weapon_map.keys()))
        if self.cb_spawn_wep['values']: self.cb_spawn_wep.current(0)
        self.cb_spawn_wep.pack(fill=tk.X)
        ttk.Button(wep_grp, text="Craft Weapon", command=lambda: self.craft_item(self.cb_spawn_wep, self.weapon_map)).pack(fill=tk.X, pady=2)

    def setup_stats_tab(self):
        self.info_labels = {}
        f_gen = ttk.LabelFrame(self.tab_stats, text="General", padding=5)
        f_gen.pack(fill=tk.X, pady=5)
        
        row_name = ttk.Frame(f_gen)
        row_name.pack(fill=tk.X, pady=2)
        ttk.Label(row_name, text="Name:", width=20, anchor=tk.W).pack(side=tk.LEFT)
        self.var_char_name = tk.StringVar()
        self.entry_name = ttk.Entry(row_name, textvariable=self.var_char_name)
        self.entry_name.pack(side=tk.RIGHT, fill=tk.X, expand=True)
        self.var_char_name.trace_add("write", self.on_name_change)
        
        for k in ["speciesName", "characterClassName", "characterSubClassName", "characterLevel", "gold", "stars", "alignmentValue"]:
            self.create_info_row(f_gen, k.replace("character", "").title(), k)

        f_attr = ttk.LabelFrame(self.tab_stats, text="Attributes (Base | Total)", padding=5)
        f_attr.pack(fill=tk.X, pady=5)
        
        # Header for attributes
        row_h = ttk.Frame(f_attr)
        row_h.pack(fill=tk.X)
        ttk.Label(row_h, text="Stat", width=12, font=("Arial", 8, "bold")).pack(side=tk.LEFT)
        ttk.Label(row_h, text="Base", width=8, anchor=tk.E, font=("Arial", 8, "bold")).pack(side=tk.LEFT)
        ttk.Label(row_h, text="Total", width=8, anchor=tk.E, font=("Arial", 8, "bold")).pack(side=tk.LEFT)

        for stat in STAT_KEYS:
            self.create_stat_row(f_attr, stat)
            
        self.lbl_skill_count = ttk.Label(self.tab_stats, text="Skills: 0", font=("Arial", 9, "bold"))
        self.lbl_skill_count.pack(pady=10)

    def create_info_row(self, parent, label_text, key):
        row = ttk.Frame(parent)
        row.pack(fill=tk.X)
        ttk.Label(row, text=label_text + ":", width=20, anchor=tk.W).pack(side=tk.LEFT)
        lbl_val = ttk.Label(row, text="-", anchor=tk.E, font=("Consolas", 10))
        lbl_val.pack(side=tk.RIGHT)
        self.info_labels[key] = lbl_val

    def create_stat_row(self, parent, stat):
        row = ttk.Frame(parent)
        row.pack(fill=tk.X)
        ttk.Label(row, text=stat + ":", width=12, anchor=tk.W).pack(side=tk.LEFT)
        
        lbl_base = ttk.Label(row, text="-", width=8, anchor=tk.E, font=("Consolas", 10))
        lbl_base.pack(side=tk.LEFT)
        self.info_labels[f"base{stat}"] = lbl_base
        
        lbl_total = ttk.Label(row, text="-", width=8, anchor=tk.E, font=("Consolas", 10, "bold"), foreground="blue")
        lbl_total.pack(side=tk.LEFT)
        self.info_labels[f"total{stat}"] = lbl_total

    def on_name_change(self, *args):
        if not self.data: return
        val = self.var_char_name.get()
        if "gladiatorData" in self.data:
            self.data["gladiatorData"]["characterName"] = val

    def setup_paper_doll(self):
        self.doll_frame = ttk.LabelFrame(self.tab_doll, text="Equipped Gear (Click to Change)", padding=20)
        self.doll_frame.pack(fill=tk.BOTH, expand=True)
        self.slots_ui = {}
        
        self.create_slot_btn("Head", 0, 1)
        self.create_slot_btn("Shoulders", 1, 0)
        
        torso_f = ttk.LabelFrame(self.doll_frame, text="Torso", padding=5)
        torso_f.grid(row=1, column=1, padx=10, pady=10, sticky="nsew")
        
        f_body = ttk.Frame(torso_f)
        f_body.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)
        btn_body = ttk.Button(f_body, text="Body", command=lambda: self.on_slot_click("Torso"))
        btn_body.pack(fill=tk.BOTH, expand=True)
        self.slots_ui["Torso"] = btn_body
        
        f_cape = ttk.Frame(torso_f)
        f_cape.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=2)
        btn_cape = ttk.Button(f_cape, text="Cape", command=lambda: self.on_slot_click("Cape"))
        btn_cape.pack(fill=tk.BOTH, expand=True)
        self.slots_ui["Cape"] = btn_cape
        
        self.create_slot_btn("Gauntlets", 1, 2)
        self.create_slot_btn("Weapon", 2, 0)
        self.create_slot_btn("Legs", 2, 1)
        self.create_slot_btn("OffHand", 2, 2)
        self.create_slot_btn("Feet", 3, 1)
        
        ttk.Button(self.doll_frame, text="Align All Equipped", command=self.align_all_gear).grid(row=4, column=0, columnspan=3, sticky="ew", pady=20)

    def create_slot_btn(self, name, r, c):
        container = ttk.Frame(self.doll_frame)
        container.grid(row=r, column=c, padx=2, pady=2, sticky="nsew")
        btn = ttk.Button(container, text=name, width=15)
        btn.pack(fill=tk.BOTH, expand=True)
        btn.configure(command=lambda s=name: self.on_slot_click(s))
        self.slots_ui[name] = btn

    def wipe_inventory(self):
        if not self.data: return
        if not messagebox.askyesno("Confirm Wipe", "Delete ALL inventory items?"): return
        self.data['inventoryData'] = {}
        self.log("Inventory wiped completely.")
        self.lbl_detail.config(text="")
        self.btn_apply_item.config(state=tk.DISABLED)
        self.cb_slot1.set('')
        self.cb_slot2.set('')
        self.var_ext_enchant.set(False)
        self.update_ui_all()

    def setup_persistent_inventory(self):
        lbl = ttk.Label(self.right_frame, text="Inventory (Select to Edit)", font=("Arial", 10, "bold"))
        lbl.pack(pady=5)
        
        # Revert to Listbox
        self.inv_list = tk.Listbox(self.right_frame, height=20, exportselection=False, font=("Consolas", 9))
        self.inv_list.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.inv_list.bind('<<ListboxSelect>>', self.on_inv_select)
        
        self.btn_wipe = ttk.Button(self.right_frame, text="🗑 Wipe Inventory", command=self.wipe_inventory)
        self.btn_wipe.pack(fill=tk.X, padx=5, pady=2)
        
        self.lbl_detail = ttk.Label(self.right_frame, text="", foreground="blue", wraplength=280, justify=tk.LEFT)
        self.lbl_detail.pack(fill=tk.X, padx=5, pady=5)
        
        self.edit_frame = ttk.LabelFrame(self.right_frame, text="Enchantment Editor", padding=10)
        self.edit_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.var_ext_enchant = tk.BooleanVar()
        ttk.Label(self.edit_frame, text="Slot 1 (Prefix/Rune):").pack(anchor=tk.W)
        self.cb_slot1 = ttk.Combobox(self.edit_frame, state="readonly")
        self.cb_slot1.pack(fill=tk.X, pady=2)
        self.cb_slot1.bind("<<ComboboxSelected>>", self.on_slot1_changed)
        
        ttk.Label(self.edit_frame, text="Slot 2 (Suffix):").pack(anchor=tk.W)
        self.cb_slot2 = ttk.Combobox(self.edit_frame, state="readonly")
        self.cb_slot2.pack(fill=tk.X, pady=2)
        
        self.chk_ext_enchant = ttk.Checkbutton(self.edit_frame, text="Extended Mode (Weapon Only)", variable=self.var_ext_enchant, command=self.on_slot1_changed)
        self.chk_ext_enchant.pack(anchor=tk.W, pady=5)
        
        self.btn_apply_item = ttk.Button(self.edit_frame, text="Apply Enchantments", command=self.apply_item_changes, state=tk.DISABLED)
        self.btn_apply_item.pack(fill=tk.X, pady=5)

    def log(self, message):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"> {message}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def toggle_buttons(self, state):
        for child in self.cheats_frame.winfo_children():
            try: child.config(state=state)
            except: pass
        self.btn_save.config(state=state)
        self.btn_debug.config(state=state)
        self.btn_skills.config(state=state)        
        self.btn_allocator.config(state=state) 
        self.cb_spawn_armor.config(state="readonly" if state == tk.NORMAL else tk.DISABLED)
        self.cb_spawn_wep.config(state="readonly" if state == tk.NORMAL else tk.DISABLED)

    def update_ui_all(self):
        if not self.data: return
        self.calculate_total_stats()

        g = self.data.get('gladiatorData', {})
        
        for key, lbl in self.info_labels.items():
            val = g.get(key, "?")
            if isinstance(val, dict) and 'val' in val: val = val['val']
            lbl.config(text=str(val))
            
        self.var_char_name.set(g.get("characterName", ""))
        skills = self.data.get('skillsData', {})
        self.lbl_skill_count.config(text=f"Skills Learned: {len(skills)}")
        self.refresh_paper_doll()
        
        self.inv_list.delete(0, tk.END)

        self.inv_keys_map = []
        inv_data = self.data.get('inventoryData', {})
        for key, item in inv_data.items():
            self.inv_keys_map.append(key)
            item_id = item.get('ID', 0)
            db_info = GEAR_DB.get(item_id, {"name": f"Unknown ({item_id})", "slot": "?"})
            name = db_info["name"]
            lvl = item.get('itemLevel', 1)
            rarity = item.get('itemRarity', 'common')
            
            extra = []
            p = BLUEPRINTS.get(item.get('itemPrefix', 0), 'None')
            if p != 'None': extra.append(f"P:{p}")
            s = BLUEPRINTS.get(item.get('itemSuffix', 0), 'None')
            if s != 'None': extra.append(f"S:{s}")
            r = RUNES.get(item.get('runeID', 0), 'None')
            if r != 'None': extra.append(f"R:{r}")
            
            extra_str = f" | {', '.join(extra)}" if extra else ""
            
            is_equipped = item.get('itemEquipped', False)
            equipped_marker = "[E] " if is_equipped else ""
            display = f"{equipped_marker}{name} | Lv{lvl} {rarity}{extra_str}"
            
            self.inv_list.insert(tk.END, display)
            if is_equipped:
                self.inv_list.itemconfig(tk.END, foreground='blue')

    def refresh_paper_doll(self):
        inv_data = self.data.get('inventoryData', {})
        for s, btn in self.slots_ui.items():
            btn.config(text=s, state=tk.NORMAL)
            CreateToolTip(btn, "Empty")
            
        equipped = {}
        for k, v in inv_data.items():
            if v.get('itemEquipped'):
                mid = v.get('ID')
                if mid not in GEAR_DB: continue
                info = GEAR_DB[mid]
                base_slot = info['slot']
                ui_slot = base_slot
                if base_slot == 'Weapon':
                    ui_slot = 'OffHand' if v.get('inAltHand') else 'Weapon'
                equipped[ui_slot] = v
                
        for slot, item in equipped.items():
            if slot not in self.slots_ui: continue
            mid = item.get('ID')
            name = GEAR_DB[mid]['name']
            self.slots_ui[slot].config(text=f"{name}\nLv{item.get('itemLevel')}")
            
            tip = f"ID: {mid}\nRarity: {item.get('itemRarity')}\n"
            p = item.get('itemPrefix', 0)
            if p: tip += f"Prefix: {BLUEPRINTS.get(p)}\n"
            s = item.get('itemSuffix', 0)
            if s: tip += f"Suffix: {BLUEPRINTS.get(s)}\n"
            r = item.get('runeID', 0)
            if r: tip += f"Rune: {RUNES.get(r)}\n"
            CreateToolTip(self.slots_ui[slot], tip)
            
            if slot == 'Weapon' and GEAR_DB[mid]['2h']:
                if 'OffHand' in self.slots_ui:
                    self.slots_ui['OffHand'].config(text="(2H Occupied)", state=tk.DISABLED)

    def load_file(self):
        file_path = filedialog.askopenfilename(filetypes=[("Godot Save", "*.dat"), ("All Files", "*.*")])
        if not file_path: return
        try:
            self.data, self.mode = load_dat_file(file_path)
            self.current_file_path = file_path
            
            self.max_unique_id = 0
            inv = self.data.get('inventoryData', {})
            for k, v in inv.items():
                uid = v.get('uniqueItemID', 0)
                if uid > self.max_unique_id: self.max_unique_id = uid
            
            # Auto-unequip unknown items
            inv = self.data.get('inventoryData', {})
            unequipped_count = 0
            for k, v in inv.items():
                if v.get('itemEquipped') and v.get('ID') not in GEAR_DB:
                    v['itemEquipped'] = False
                    v['inAltHand'] = False
                    unequipped_count += 1
            
            if unequipped_count > 0:
                self.log(f"Automatically unequipped {unequipped_count} unknown items.")
            
            self.dump_yaml_to_disk()
            self.lbl_status.config(text=f"Loaded: {os.path.basename(file_path)}", foreground="green")
            self.toggle_buttons(tk.NORMAL)
            self.log(f"Loaded file successfully.")
            self.update_ui_all()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load file:\n{str(e)}")
            self.log(f"Error loading file: {e}")

    def save_file(self):
        if not self.data: return
        self.repair_data()
        # Recalculate total stats one last time before save
        self.calculate_total_stats()
        
        file_path = filedialog.asksaveasfilename(defaultextension=".dat", initialfile=os.path.basename(self.current_file_path), filetypes=[("Godot Save", "*.dat")])
        if not file_path: return
        try:
            save_dat_file(self.data, self.mode, file_path)
            messagebox.showinfo("Success", f"File saved to:\n{file_path}")
            self.log(f"Saved file to {file_path}")            
            # 2. REFRESH UI to match new keys
            self.update_ui_all() 
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save file:\n{str(e)}")
            self.log(f"Error saving file: {e}")

    def dump_yaml_to_disk(self):
        if not self.data: return
        try:
            dump_path = "debug_dump.yaml"
            with open(dump_path, "w") as f:
                yaml.dump(self.data, f, default_flow_style=False, sort_keys=False)
            self.log("Debug YAML exported to working directory.")
        except Exception as e:
            self.log(f"Failed to dump YAML: {e}")

    def open_debug_yaml(self):
        self.dump_yaml_to_disk()
        try:
            path = os.path.abspath("debug_dump.yaml")
            self.log(f"Opening: {path}")
            if os.name == 'nt':
                os.startfile(path)
            else:
                import subprocess
                opener = 'open' if os.uname().sysname == 'Darwin' else 'xdg-open'
                subprocess.call([opener, path])
        except Exception as e:
            messagebox.showerror("Error", f"Could not open YAML file:\n{e}")

    # --- CHEAT IMPLEMENTATIONS ---
    def cheat_max_level(self):
        if 'gladiatorData' in self.data:
            set_safe_val(self.data['gladiatorData'], 'characterLevel', 100)
            self.log("Set Level to 100")
            self.update_ui_all()

    def cheat_wealth(self):
        if 'gladiatorData' in self.data:
            g_data = self.data['gladiatorData']
            lvl = get_safe_val(g_data.get('characterLevel', 1))
            new_gold = lvl * lvl * 5000
            new_stars = lvl * 100
            set_safe_val(g_data, 'gold', new_gold)
            set_safe_val(g_data, 'stars', new_stars)
            self.log("Maximized Gold & Stars")
            self.update_ui_all()

    def cheat_alignment(self, is_holy):
        g_data = self.data.get('gladiatorData', {})
        species = get_safe_val(g_data.get('speciesNum', 0))
        subclass = g_data.get('characterSubClassName', "").upper()
        if is_holy:
            if species == 15 or subclass in ["DARK_PALADIN", "THUG"]:
                messagebox.showwarning("Restricted", "Cannot be Holy due to restrictions.")
                return
        else:
            if subclass in ["ZEN_MONK", "PALADIN"]:
                messagebox.showwarning("Restricted", "Cannot be Unholy due to restrictions.")
                return
        val = 1000 if is_holy else -1000
        set_safe_val(g_data, 'alignmentValue', val)
        self.log(f"Set Alignment to {val}")
        self.update_ui_all()

    def cheat_unlock_skills(self):
        if 'skillsData' not in self.data: self.data['skillsData'] = {}
        skills_dict = self.data['skillsData']
        count = 0
        for skill_id in ALL_SKILLS_LIST.keys():
            str_id = str(skill_id)
            if str_id not in skills_dict:
                skills_dict[str_id] = {"ID": skill_id, "skillID": skill_id, "itemID": 0}
                count += 1
        self.log(f"Unlocked {count} new skills!")
        self.update_ui_all()

    def open_allocator(self):
        StatAllocatorWindow(self.root, self.data, self.apply_stats)

    def apply_stats(self, new_values):
        g_data = self.data['gladiatorData']
        for stat, val in new_values.items():
            set_safe_val(g_data, f"base{stat}", val)
        self.log("Stats Re-allocated!")
        self.update_ui_all()

    def on_slot_click(self, slot_name):
        inv = self.data.get('inventoryData', {})
        compatible = []
        for k, v in inv.items():
            mid = v.get('ID')
            if mid not in GEAR_DB: continue
            info = GEAR_DB[mid]
            is_match = False
            if slot_name == 'OffHand':
                if info['slot'] == 'OffHand' or (info['slot'] == 'Weapon' and not info['2h']): is_match = True
            elif slot_name == 'Weapon':
                if info['slot'] == 'Weapon': is_match = True
            else:
                if info['slot'] == slot_name: is_match = True
            if is_match:
                compatible.append((k, v, info['name']))
        
        ItemSelectorWindow(self.root, compatible, slot_name, lambda k: self.equip_item(k, slot_name))

    def equip_item(self, key, slot_name):
        inv = self.data.get('inventoryData', {})
        item = inv[key]
        info = GEAR_DB[item.get('ID')]
        
        for k, v in inv.items():
            if v.get('itemEquipped'):
                v_info = GEAR_DB.get(v.get('ID'), {})
                v_slot = v_info.get('slot')
                
                # Auto Unequip Logic
                should_unequip = False
                if slot_name == 'Weapon':
                    if v_slot == 'Weapon' and not v.get('inAltHand'): should_unequip = True
                    if info['2h'] and v.get('inAltHand'): should_unequip = True
                elif slot_name == 'OffHand':
                    if v.get('inAltHand'): should_unequip = True
                    if v_slot == 'Weapon' and v_info.get('2h') and not v.get('inAltHand'): should_unequip = True
                elif v_slot == slot_name:
                    should_unequip = True
                
                if should_unequip:
                    v['itemEquipped'] = False
        
        item['itemEquipped'] = True
        if slot_name == 'OffHand':
            item['inAltHand'] = True
        else:
            item['inAltHand'] = False
            
        self.update_ui_all()

    def align_all_gear(self):
        if not self.data: return
        align = get_safe_val(self.data['gladiatorData'].get('alignmentValue', 0))
        target = 1 if align > 0 else -1 if align < 0 else 0
        count = 0
        for k, item in self.data.get('inventoryData', {}).items():
            if item.get('itemEquipped'):
                item['alignmentValue'] = target
                count += 1
        self.log(f"Aligned {count} items to {target}")
        self.update_ui_all()

    def on_inv_select(self, event):
        sel_idx = self.inv_list.curselection()
        if not sel_idx: return
        index = int(sel_idx[0])
        
        if index >= len(self.inv_keys_map):
            self.log("Error: Selection index out of sync with data map.")
            return

        key = self.inv_keys_map[index]
        
        if key not in self.data['inventoryData']:
            self.log(f"Error: Item key '{key}' not found in data. Refreshing UI.")
            self.update_ui_all() 
            return

        item = self.data['inventoryData'][key]
        
        # ... (Rest of the logic remains the same) ...
        item_id = item.get('ID', 0)
        p = BLUEPRINTS.get(item.get('itemPrefix', 0), 'None')
        s = BLUEPRINTS.get(item.get('itemSuffix', 0), 'None')
        r = RUNES.get(item.get('runeID', 0), 'None')
        
        align_val = item.get('alignmentValue', 0)
        self.lbl_detail.config(text=f"ID: {item_id}\nPrefix: {p}\nSuffix: {s}\nRune: {r}\nAlign: {align_val}")
        
        is_weapon = False
        if item_id in GEAR_DB:
            is_weapon = (GEAR_DB[item_id]['slot'] == 'Weapon')
            
        if is_weapon:
            self.chk_ext_enchant.config(state=tk.NORMAL)
        else:
            self.chk_ext_enchant.config(state=tk.DISABLED)
            self.var_ext_enchant.set(False)

        slot1_vals = []
        for k, v in BLUEPRINTS.items(): slot1_vals.append(f"BP: {k} - {v}")
        
        if is_weapon:
            for k, v in RUNES.items(): 
                if k != 0: slot1_vals.append(f"RUNE: {k} - {v}")
        
        self.cb_slot1['values'] = slot1_vals
        
        slot2_vals = [f"BP: {k} - {v}" for k, v in BLUEPRINTS.items()]
        self.cb_slot2['values'] = slot2_vals
        
        rune = item.get('runeID', 0)
        prefix = item.get('itemPrefix', 0)
        suffix = item.get('itemSuffix', 0)
        
        if rune > 0: 
            self.set_combo_text(self.cb_slot1, rune, RUNES, "RUNE")
        else: 
            self.set_combo_text(self.cb_slot1, prefix, BLUEPRINTS, "BP")
            
        self.set_combo_text(self.cb_slot2, suffix, BLUEPRINTS, "BP")
        
        self.selected_inv_key = key
        self.btn_apply_item.config(state=tk.NORMAL)
        
        if is_weapon and rune > 0:
            self.var_ext_enchant.set(True)
            self.on_slot1_changed()
        elif is_weapon:
            pass
            
        self.on_slot1_changed()

    def set_combo_text(self, combo, val, map_dict, type_prefix):
        txt = f"{type_prefix}: {val} - {map_dict.get(val, 'Unknown')}"
        for v in combo['values']:
            if str(val) in v and type_prefix in v:
                combo.set(v)
                return
        combo.set(txt)

    def get_combo_id(self, combo_str):
        try: return int(combo_str.split(":")[1].split("-")[0].strip())
        except: return 0

    def on_slot1_changed(self, event=None):
        val = self.cb_slot1.get()
        if "RUNE" in val and not self.var_ext_enchant.get():
            self.cb_slot2.set("Locked (Rune in Slot 1)")
            self.cb_slot2.state(["disabled"])
        else:
            self.cb_slot2.state(["!disabled"])

    def apply_item_changes(self):
        if not hasattr(self, 'selected_inv_key'): return
        item = self.data['inventoryData'][self.selected_inv_key]
        s1 = self.cb_slot1.get()
        s2 = self.cb_slot2.get()
        id1 = self.get_combo_id(s1)
        id2 = self.get_combo_id(s2)
        
        is_rune = "RUNE" in s1
        if is_rune:
            item['runeID'] = id1
            item['itemPrefix'] = 0
            item['itemSuffix'] = id2 if self.var_ext_enchant.get() else 0
        else:
            item['runeID'] = 0
            item['itemPrefix'] = id1
            item['itemSuffix'] = id2
            
        has_bp = (item.get('itemPrefix', 0) > 0) or (item.get('itemSuffix', 0) > 0)
        has_rune = (item.get('runeID', 0) > 0)
        
        # Default Rarity
        item_id = item.get('ID', 0)
        rarity = "common"
        
        if has_bp:
            # WEAPON RARITY FIX: If ID >= 10000 (Weapons), use 'unique' instead of 'legendary'
            if item_id >= 10000:
                rarity = "unique"
            else:
                rarity = "legendary"
            item['itemLevel'] = 100
        elif has_rune:
            rarity = "epic"
            item['itemLevel'] = 100
            
        item['itemRarity'] = rarity
            
        self.log(f"Updated Item {item.get('ID')}")
        self.update_ui_all()

    def craft_item(self, combo, map_dict):
        try:
            txt = combo.get()
            item_id = map_dict[txt]
        except: return

        inv_data = self.data['inventoryData']
        
        # --- FIX START ---
        # Robustly find the next available integer ID
        existing_ids = set()
        for k in inv_data.keys():
            if k.startswith("__i:"):
                try: existing_ids.add(int(k.split(":")[1]))
                except: pass
            elif k.isdigit():
                existing_ids.add(int(k))
        
        next_id = 0
        while next_id in existing_ids:
            next_id += 1
            
        new_key = f"__i:{next_id}"
        # --- FIX END ---

        align = 0
        if self.craft_align_var.get():
            char_align = get_safe_val(self.data['gladiatorData'].get('alignmentValue', 0))
            if char_align > 0: align = 1
            elif char_align < 0: align = -1

        def get_id(cb):
            val = cb.get()
            if not val or "None" in val: return 0
            try: return int(val.split(':')[0])
            except: return 0

        p_id = get_id(self.cb_craft_prefix)
        s_id = get_id(self.cb_craft_suffix)
        r_id = get_id(self.cb_craft_rune)

        final_prefix = 0
        final_suffix = 0
        final_rune = 0
        
        item_info = GEAR_DB.get(item_id, {})
        is_weapon = (item_info.get('slot') == 'Weapon')

        if r_id > 0 and not is_weapon:
            self.log("Warning: Runes are for Weapons only.")
            r_id = 0
        
        if r_id > 0:
            final_rune = r_id
            final_suffix = s_id if s_id > 0 else 0
        else:
            final_prefix = p_id
            final_suffix = s_id

        level = 100
        rarity = "common"
        if final_prefix > 0 or final_suffix > 0: 
            if item_id >= 10000: rarity = "unique"
            else: rarity = "legendary"
        elif final_rune > 0: rarity = "epic"

        self.max_unique_id += 1
        
        new_item = {
            "ID": item_id,
            "itemSkill": 0,
            "itemPrefix": final_prefix,
            "itemSuffix": final_suffix,
            "runeID": final_rune,
            "itemCurrentQty": 1, "itemMaxQty": 1,
            "itemEquipped": False, "inAltHand": False,
            "itemRarity": rarity,
            "itemLevel": level,
            "alignmentValue": align,
            "uniqueItemID": self.max_unique_id
        }

        inv_data[new_key] = new_item
        self.log(f"Crafted {item_info.get('name')}")
        
        if self.auto_equip_var.get():
            target_slot = item_info.get('slot')
            
            # SMART AUTO-EQUIP LOGIC
            # If crafting a 1H weapon and main hand is occupied by a 1H weapon, try to equip to OffHand.
            if target_slot == 'Weapon' and not item_info.get('2h'):
                main_hand_busy = False
                off_hand_busy = False
                
                for k, v in inv_data.items():
                    if v.get('itemEquipped'):
                        mid = v.get('ID')
                        if mid not in GEAR_DB: continue
                        v_info = GEAR_DB[mid]
                        
                        # Check Main Hand Occupancy
                        if v_info['slot'] == 'Weapon' and not v.get('inAltHand'):
                            main_hand_busy = True
                        
                        # Check Off Hand Occupancy (Shield or Dual Wield)
                        if v_info['slot'] == 'OffHand':
                            off_hand_busy = True
                        if v.get('inAltHand'):
                            off_hand_busy = True

                if main_hand_busy and not off_hand_busy:
                    target_slot = 'OffHand'
            
            self.equip_item(new_key, target_slot)
            
        self.update_ui_all()

if __name__ == "__main__":
    root = tk.Tk()
    app = GladiatorEditorApp(root)
    root.mainloop()
