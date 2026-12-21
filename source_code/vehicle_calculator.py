import tkinter as tk
from tkinter import ttk, messagebox
from dataclasses import dataclass
from typing import List, Optional
import json
import copy
import os
import sys

APP_VERSION = "1.0.1"

# Where the exe or the script actually lives. The config has to be read and written
# next to it, not in whatever directory the program happened to be launched from.
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

# A windowed build has no console attached: sys.stdout and sys.stderr are None there,
# and the first print() would take the whole program down with an AttributeError.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

MAX_QL = 100.0    # highest quality an item can reach in game
MAX_WOA = 110     # 100 max cast + 5 benediction + 5 from improving

# Client cap (MovementChecker: |step| <= 0.65 m/tick, 24 ticks/s): 0.65*86.4 = 56.16 km/h = 78 steps
CLIENT_MAX_STEPS = 78

# Rarity is a 0-3 level everywhere in the formula; these are the names the game shows.
RARITY_NAMES = ("None", "Rare", "Supreme", "Fantastic")


def rarity_name(level: int) -> str:
    try:
        return RARITY_NAMES[int(level)]
    except (ValueError, TypeError, IndexError):
        return RARITY_NAMES[0]


def rarity_level(name: str) -> int:
    """Name back to the 0-3 level the formula needs; tolerates an old numeric config."""
    try:
        return RARITY_NAMES.index(str(name))
    except ValueError:
        try:
            return max(0, min(3, int(float(name))))
        except (ValueError, TypeError):
            return 0

# --- Data Models ---

@dataclass
class VehicleType:
    name: str
    base_speed: float
    max_animals: int
    min_animals: int
    id: int
    base_steps: int  # Vehicle's base steps (Wagon: 15, Large Cart: 16)

@dataclass
class ShoeConfig:
    ql: float = 0.0
    woa: float = 0.0
    rarity: int = 0  # 0: Normal, 1: Rare, 2: Supreme, 3: Fantastic

@dataclass
class CreatureConfig:
    name: str = "Horse"
    strength: float = 20.0
    # Traits (Official version)
    trait_color: bool = False  # Ebony Black / Molten - still works in the official version
    trait_stronger: bool = False  # RARE
    trait_nimble: bool = False  # RARE
    trait_strong_legs_new: bool = False
    trait_strong_body: bool = False
    trait_carry_more: bool = False
    trait_easy_on_gear: bool = False
    # Equipment
    shoes: List[ShoeConfig] = None
    is_domestic: bool = True

    def __post_init__(self):
        if self.shoes is None:
            self.shoes = []

# --- Core Logic ---

class SpeedCalculator:
    def __init__(self):
        self.vehicles = {
            "Large Cart": VehicleType("Large Cart", 0.75, 2, 1, 539, 16),
            "Wagon": VehicleType("Wagon", 0.70, 4, 2, 850, 15),
            "Ship/Creature Transporter": VehicleType("Ship/Creature Transporter", 0.50, 2, 1, 853, 15),  # ID 853 (Ship) / 1410 (Creature)
            # Measured in game 2026-12-19: base 0.825 (bracket [0.82482, 0.82520)), 1 hitch slot.
            # "Sleek chariot" is only a skin - same parameters.
            "Sturdy Chariot": VehicleType("Sturdy Chariot", 0.825, 1, 1, 0, 18),
        }
        
    def calculate_mount_speed_mod(self, creature: CreatureConfig, trait_bonuses: dict, enchant_offset: float = 0.0) -> float:
        # Base modifier: 0.5 + 0.4 (Hunger < 10k, Dmg < 10k) = 0.9 for well-kept animal
        # We assume optimal condition for "Max Speed" calculation
        mod = 0.9
        
        # Traits - read bonuses from settings
        if creature.trait_color: mod += trait_bonuses.get("color", 0.025)
        if creature.trait_stronger: mod += trait_bonuses.get("stronger", 0.0)
        if creature.trait_nimble: mod += trait_bonuses.get("nimble", 0.0)
        if creature.trait_strong_legs_new: mod += trait_bonuses.get("strong_legs_new", 0.1)
        if creature.trait_strong_body: mod += trait_bonuses.get("strong_body", 0.0)
        if creature.trait_carry_more: mod += trait_bonuses.get("carry_more", 0.0)
        if creature.trait_easy_on_gear: mod += trait_bonuses.get("easy_on_gear", 0.0)
            
        # Horseshoes: server gate is isHorse() || isUnicorn().
        # Confirmed in game for horse, hell horse and donkey (2026-12-19); mule assumed, untested.
        # Up to 4 shoes, each counted separately: max(10, currentQL)/2000 + WoA/2000 + rarity*0.03
        if creature.shoes and can_wear_shoes(creature.name):
            total_shoe_bonus = 0.0
            for shoe in creature.shoes:
                ql_bonus = max(10.0, shoe.ql) / 2000.0
                rarity_bonus = shoe.rarity * 0.03
                # The client displays enchant power floored to a whole number, so the real power
                # is somewhere in [shown, shown + 1). enchant_offset explores that band.
                woa_power = shoe.woa
                if woa_power > 0:
                    # At the ceiling there is nothing hidden: a shown 110 can only be 110.
                    woa_power = min(MAX_WOA, woa_power + enchant_offset)
                woa_bonus = woa_power / 2000.0
                total_shoe_bonus += (ql_bonus + rarity_bonus + woa_bonus)
            mod += total_shoe_bonus

        return mod

    def calculate_max_speed(self, vehicle: VehicleType, creatures: List[CreatureConfig], rarity: int, rune_bonus: float = 0.0, trait_bonuses: dict = None, enchant_offset: float = 0.0) -> float:
        # Validation
        if len(creatures) < vehicle.min_animals:
            return (0.0, 0, 0.0)
        if len(creatures) > vehicle.max_animals:
            creatures = creatures[:vehicle.max_animals]
        
        if trait_bonuses is None:
            trait_bonuses = {}
            
        # 1. Final Strength Calculation
        sum_dragger_contribution = 0.0
        # Use Max Animals for divisor to ensure adding more animals increases total power
        dragger_divisor = vehicle.max_animals * 10.0
        bison_count = 0

        for c in creatures:
            mount_speed_mod = self.calculate_mount_speed_mod(c, trait_bonuses, enchant_offset)
            contribution = (c.strength / dragger_divisor) * mount_speed_mod
            sum_dragger_contribution += contribution

            if "Bison" in c.name or "Buffalo" in c.name:
                bison_count += 1

        final_strength = (rarity * 0.1) + sum_dragger_contribution

        # 2. Main Formula
        raw_speed = 10.0 * final_strength * vehicle.base_speed

        # Bison bonus (Wagon only!)
        # Server (Vehicle.calculateNewVehicleSpeed): + bisonCount * maxSpeed
        # => +0.7 step per EACH bison; the rune multiplies maxSpeed, so it scales this bonus too.
        bison_bonus = 0.0
        if vehicle.id == 850:  # 850 = Wagon
            bison_bonus = bison_count * vehicle.base_speed

        final_speed = raw_speed + bison_bonus

        # Apply rune bonus (multiplicative)
        final_speed_with_rune = final_speed * (1.0 + rune_bonus)

        # Steps calculation (direct from game formula, not divided by 0.72!)
        # The server truncates to a byte (max 127) and sends that to the client.
        steps = min(127, int(final_speed_with_rune))

        # Client cap: the movement step is clamped to 0.65 m/tick => 78 steps (56.16 km/h).
        # More steps from the server no longer make you go faster.
        effective_steps = min(CLIENT_MAX_STEPS, steps)

        # Each step corresponds to 0.72 km/h
        quantized_speed = effective_steps * 0.72
        
        # Return raw, steps, and quantized values
        return (final_speed_with_rune, steps, quantized_speed)

    @staticmethod
    def has_enchanted_shoes(creatures: List[CreatureConfig]) -> bool:
        """True if any shoe has a WoA/BotD power, whose real value the client only shows floored."""
        return any(sh.woa > 0 for c in creatures for sh in (c.shoes or []))

SHOE_WEARERS = ("Horse", "Unicorn", "Donkey", "Mule")   # server gate: isHorse() || isUnicorn()


def can_wear_shoes(animal_name: str) -> bool:
    """Horses, hell horses, foals, unicorns, donkeys and mules; cattle and bears cannot."""
    return any(n in (animal_name or "") for n in SHOE_WEARERS)


def format_ql(value: float) -> str:
    """Show QL the way the game does: two decimals normally, up to four if you have them.
    Holding Alt over an item in game reveals QL to four decimals; the usual two-decimal
    display is rounded, not truncated, so the extra digits are worth typing in when known."""
    text = f"{value:.4f}".rstrip("0")
    whole, _, frac = text.partition(".")
    return f"{whole}.{frac.ljust(2, '0')}"


def parse_ql(text) -> float:
    """QL as shown in game, up to four decimals. Accepts both '91.8347' and '91,8347'.
    Clamped to the game's ceiling of 100."""
    try:
        return min(MAX_QL, max(0.0, float(str(text).strip().replace(",", "."))))
    except (ValueError, AttributeError):
        return 0.0


def parse_woa(text) -> int:
    """Enchant power. The game only ever shows it as a whole number, so we keep it whole:
    anything after a separator is dropped rather than silently inventing precision.
    Clamped to the game's ceiling of 110 (100 max cast + 5 benediction + 5 from improving)."""
    try:
        return min(MAX_WOA, max(0, int(float(str(text).strip().replace(",", ".")))))
    except (ValueError, AttributeError):
        return 0


# --- GUI ---

class AnimalFrame(ttk.LabelFrame):
    def __init__(self, parent, index, app):
        self.enabled_var = tk.BooleanVar(value=(index == 0))
        # Use a checkbutton as the label for the frame to toggle it
        self.toggle_cb = ttk.Checkbutton(parent, text=f"Animal {index+1}", variable=self.enabled_var, command=self.notify_change)
        
        super().__init__(parent, labelwidget=self.toggle_cb, padding="5")
        self.app = app  # Reference to main app for settings access
        self.available = True  # False when the vehicle has fewer hitch slots than this one
        
        # Row 0: Type, Strength
        ttk.Label(self, text="Type:").grid(row=0, column=0, sticky=tk.W)
        self.type_var = tk.StringVar(value="Horse")
        self.type_combo = ttk.Combobox(self, textvariable=self.type_var, 
                                       values=list(app.settings["animal_strength"].keys()), 
                                       width=10, state="readonly")
        self.type_combo.grid(row=0, column=1, padx=5)
        self.type_combo.bind("<<ComboboxSelected>>", self.on_type_change)
        
        # Strength (Hidden from UI per user request, tracked internally)
        self.strength_var = tk.DoubleVar(value=app.settings["animal_strength"]["Horse"])

        # Row 1: Traits (Official version traits only)
        t_frame = ttk.Frame(self)
        t_frame.grid(row=1, column=0, columnspan=4, sticky=tk.W, pady=2)
        self.traits = {
            "color": tk.BooleanVar(),  # Ebony Black / Molten - still works in the official version
            "stronger": tk.BooleanVar(),  # RARE
            "nimble": tk.BooleanVar(),  # RARE
            "strong_legs_new": tk.BooleanVar(),
            "strong_body": tk.BooleanVar(),
            "carry_more": tk.BooleanVar(),
            "easy_on_gear": tk.BooleanVar()
        }
        
        trait_labels = {
            "color": "Ebony/Molten",
            "stronger": "Stronger (R)",
            "nimble": "Nimble (R)",
            "strong_legs_new": "Strong Legs",
            "strong_body": "Strong Body",
            "carry_more": "Carry More",
            "easy_on_gear": "Easy Gear"
        }
        
        self.trait_base_labels = trait_labels
        self.trait_widgets = {}
        for key, var in self.traits.items():
            self.trait_widgets[key] = ttk.Checkbutton(
                t_frame, text=trait_labels[key], variable=var, command=self.notify_change)
        self.apply_trait_states()

        # Row 2: Shoes
        self.shoes_vars = []
        shoes_label = ttk.Label(self, text="Shoes:")
        shoes_label.grid(row=2, column=0, sticky=tk.NW, pady=2)
        shoes_frame = ttk.Frame(self)
        shoes_frame.grid(row=2, column=1, columnspan=3, sticky=tk.W)
        
        # QL is shown in game to two decimals; enchant power only ever as a whole number.
        headers = ["QL (alt = 4 dec.)", "WoA / BotD", "Rarity"]  # rarity shown by name, see RARITY_NAMES
        self.shoe_widgets = []          # everything that must grey out for a non-shoe animal
        self.shoes_label = shoes_label
        for i, h in enumerate(headers):
            lbl = ttk.Label(shoes_frame, text=h, font=("Arial", 8))
            lbl.grid(row=0, column=i)
            self.shoe_widgets.append(lbl)

        for i in range(4):
            ql_var = tk.StringVar(value="0.00")
            woa_var = tk.StringVar(value="0")
            rar_var = tk.StringVar(value=RARITY_NAMES[0])

            e1 = ttk.Entry(shoes_frame, textvariable=ql_var, width=7)
            e1.grid(row=i+1, column=0, padx=1, pady=1)
            e1.bind("<KeyRelease>", self.notify_change)
            e1.bind("<MouseWheel>", lambda e, v=ql_var: self.on_mouse_wheel(e, v, MAX_QL, whole=False))
            e1.bind("<FocusOut>", lambda e, v=ql_var: self.normalise_ql(v))

            e2 = ttk.Entry(shoes_frame, textvariable=woa_var, width=7)
            e2.grid(row=i+1, column=1, padx=1, pady=1)
            e2.bind("<KeyRelease>", self.notify_change)
            e2.bind("<FocusOut>", lambda e, v=woa_var: self.normalise_woa(v))
            e2.bind("<MouseWheel>", lambda e, v=woa_var: self.on_mouse_wheel(e, v, float(MAX_WOA), whole=True))
            
            om = ttk.OptionMenu(shoes_frame, rar_var, RARITY_NAMES[0], *RARITY_NAMES,
                                command=self.notify_change)
            om.grid(row=i+1, column=2, padx=1, pady=1)
            
            self.shoes_vars.append((ql_var, woa_var, rar_var))
            self.shoe_widgets.extend([e1, e2, om])

    def set_slot_available(self, available: bool):
        """Grey the whole slot out when the vehicle has no hitch place for it."""
        if available == self.available:
            return
        self.available = available
        if not available:
            self.enabled_var.set(False)

        flag = ["!disabled"] if available else ["disabled"]
        name = "normal" if available else "disabled"

        def walk(widget):
            for child in widget.winfo_children():
                try:
                    child.state(flag)              # ttk widgets
                except (AttributeError, tk.TclError):
                    try:
                        child.configure(state=name)  # plain tk widgets, e.g. OptionMenu
                    except tk.TclError:
                        pass
                walk(child)

        walk(self)
        try:
            self.toggle_cb.state(flag)
        except tk.TclError:
            pass
        self.apply_shoe_state()   # a re-enabled slot must still respect the species rule
        self.apply_trait_states()  # ... and zero-value traits stay greyed out

    def on_mouse_wheel(self, event, var, limit=110.0, whole=False):
        # On Windows, event.delta is 120 or -120
        delta = 1 if event.delta > 0 else -1
        current = parse_woa(var.get()) if whole else parse_ql(var.get())
        new_val = max(0.0, min(limit, current + delta))
        var.set(str(int(new_val)) if whole else format_ql(new_val))
        self.notify_change()

    def normalise_woa(self, var):
        """Drop anything after the separator: the game never shows fractional enchant power."""
        var.set(str(parse_woa(var.get())))
        self.notify_change()

    def normalise_ql(self, var):
        """Tidy the field without losing precision: at least two decimals, at most four."""
        var.set(format_ql(parse_ql(var.get())))
        self.notify_change()

    def apply_trait_states(self):
        """Grey out traits worth 0.0, since ticking them cannot change the answer.

        Driven by the configured bonuses rather than a fixed list, so editing a value in
        Settings immediately enables or disables the matching checkbox.

        The ones that do nothing carry a long explanatory label, so they are laid out on
        rows of their own. Putting them in the four-column grid pushed the trait after
        them off the edge of the frame, where it could not be ticked at all.
        """
        bonuses = self.app.settings.get("trait_bonuses", {})
        widgets = getattr(self, "trait_widgets", None)
        if not widgets:
            return

        live, dead = [], []
        for key, cb in widgets.items():
            is_dead = float(bonuses.get(key, 0.0)) == 0.0
            cb.configure(text=self.trait_base_labels[key]
                         + (" - no effect on max speed" if is_dead else ""))
            if is_dead:
                self.traits[key].set(False)
            # a slot the vehicle cannot hitch stays disabled regardless
            cb.state(["disabled"] if (is_dead or not self.available) else ["!disabled"])
            (dead if is_dead else live).append(cb)

        cols = 3
        row = 0
        for i, cb in enumerate(live):          # short labels, three to a row
            cb.grid(row=row + i // cols, column=i % cols, padx=2, pady=1, sticky=tk.W)
        row += (len(live) + cols - 1) // cols
        for cb in dead:                        # one per row, spanning the grid
            cb.grid(row=row, column=0, columnspan=cols, padx=2, pady=1, sticky=tk.W)
            row += 1

    def apply_shoe_state(self):
        """Grey the shoe fields out for animals that cannot be shod (cattle, bears)."""
        animal = self.type_var.get()
        usable = self.available and can_wear_shoes(animal)
        # Unicorns accept only gold, silver, electrum or empyrean shoes.
        # That is a limit on what you can fit, not on the bonus: the formula ignores the metal.
        self.shoes_label.configure(text="Shoes (Au/Ag/El/Emp):" if "Unicorn" in animal else "Shoes:")
        flag = ["!disabled"] if usable else ["disabled"]
        name = "normal" if usable else "disabled"
        for w in [self.shoes_label] + self.shoe_widgets:
            try:
                w.state(flag)
            except (AttributeError, tk.TclError):
                try:
                    w.configure(state=name)
                except tk.TclError:
                    pass

    def on_type_change(self, event):
        t = self.type_var.get()
        if t in self.app.settings["animal_strength"]:
            self.strength_var.set(self.app.settings["animal_strength"][t])
        self.apply_shoe_state()
        self.notify_change()

    def notify_change(self, *args):
        if hasattr(self.app, 'update_result'):
            self.app.update_result()

    def get_config(self) -> CreatureConfig:
        if not self.enabled_var.get():
            return None
            
        shoes = []
        for ql, woa, rar in self.shoes_vars:
            ql_val, woa_val = parse_ql(ql.get()), parse_woa(woa.get())
            rar_val = rarity_level(rar.get())
            if ql_val > 0 or woa_val > 0 or rar_val > 0:
                shoes.append(ShoeConfig(ql_val, float(woa_val), rar_val))
                
        return CreatureConfig(
            name=self.type_var.get(),
            strength=self.strength_var.get(),
            trait_color=self.traits["color"].get(),
            trait_stronger=self.traits["stronger"].get(),
            trait_nimble=self.traits["nimble"].get(),
            trait_strong_legs_new=self.traits["strong_legs_new"].get(),
            trait_strong_body=self.traits["strong_body"].get(),
            trait_carry_more=self.traits["carry_more"].get(),
            trait_easy_on_gear=self.traits["easy_on_gear"].get(),
            shoes=shoes,
            is_domestic=self.type_var.get() in ["Horse", "Bison", "Cow", "Bull", "Donkey", "Mule"]
        )

class CalculatorApp(tk.Tk):
    CONFIG_FILE = os.path.join(APP_DIR, "calculator_config.json")
    
    def __init__(self):
        super().__init__()
        self.title(f"Wurm Max Speed Calculator {APP_VERSION}")
        
        self.calculator = SpeedCalculator()
        self.animal_frames = []
        
        # Settings dictionary - user-editable parameters
        # Default values
        self.default_settings = {
            "animal_strength": {
                "Horse": 25.0,
                "Bison": 25.0,
                "Hell Horse": 35.0,
                "Unicorn": 30.0,
                "Brown Bear": 30.0,
                "Black Bear": 26.0,
                "Cow": 20.0,
                "Bull": 25.0,
                "Donkey": 25.0,   # measured 2026-12-19: 18 steps on a chariot => 24.24 <= BS < 25.59
                "Mule": 30.0    # measured 2026-12-19: BS in [29.887, 30.094) from enchant-free runs
            },
            "trait_bonuses": {
                # Measured in game 2026-12-19 (16 runs on Hell Horses)
                "color": 0.025,       # Ebony Black / Molten - same value as on the old server
                "stronger": 0.2,      # RARE - STRONGER bit 41, measured 2026-12-20 on Peppergallant
                "nimble": 0.0,        # RARE - MAXSLOPE bit 42. Measured 2026-12-20: no effect on max speed;
                                      # it raises the slope limit 40 -> 43 instead, and only when every
                                      # animal on the vehicle carries the trait
                "strong_legs_new": 0.15,   # EXTRA_CARRY bit 48 "It has strong legs"
                "strong_body": 0.15,       # STRONG bit 3
                "carry_more": 0.25,        # PACK bit 5 - the strongest Draft trait
                "easy_on_gear": 0.0        # EASY_GEAR bit 50 - no effect on max speed
            }
        }
        
        # Load settings from file or use defaults
        self.settings = self.load_settings()
        
        self.setup_gui()
        self.update_result()
        self.fit_to_contents()

    def fit_to_contents(self):
        """Size the window to whatever the widgets actually need.

        The size used to be hard-coded at 900x700, so adding a row anywhere silently cut
        off the bottom of the animal frames - the fourth horseshoe became unreachable.
        """
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        # never taller or wider than the screen it opens on
        w = min(w, self.winfo_screenwidth() - 40)
        h = min(h, self.winfo_screenheight() - 80)
        self.minsize(w, h)
        self.geometry(f"{w}x{h}")
    
    def load_settings(self):
        """Load settings from JSON file, or return defaults if file doesn't exist"""
        if os.path.exists(self.CONFIG_FILE):
            try:
                with open(self.CONFIG_FILE, 'r') as f:
                    loaded = json.load(f)
                    # Merge with defaults to ensure all keys exist (in case new settings were added)
                    settings = self.default_settings.copy()
                    settings["animal_strength"].update(loaded.get("animal_strength", {}))
                    settings["trait_bonuses"].update(loaded.get("trait_bonuses", {}))
                    print(f"[OK] Loaded settings from {self.CONFIG_FILE}")
                    return settings
            except Exception as e:
                print(f"[WARN] Error loading config: {e}, using defaults")
                return self.default_settings.copy()
        else:
            print(f"[INFO] Config file not found, using defaults")
            return self.default_settings.copy()
    
    def save_settings(self):
        """Save current settings to JSON file"""
        try:
            with open(self.CONFIG_FILE, 'w') as f:
                json.dump(self.settings, f, indent=2)
            print(f"[OK] Settings saved to {self.CONFIG_FILE}")
        except Exception as e:
            print(f"[WARN] Error saving config: {e}")

    def setup_gui(self):        
        # Main notebook with tabs
        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Tab 1: Calculator
        calc_frame = ttk.Frame(notebook, padding="10")
        notebook.add(calc_frame, text="Calculator")
        
        # Tab 2: Settings
        settings_frame = ttk.Frame(notebook, padding="10")
        notebook.add(settings_frame, text="Settings")
        
        # Populate the tabs
        self.setup_calculator_tab(calc_frame)
        self.setup_settings_tab(settings_frame)
    
    def setup_calculator_tab(self, parent):

        # --- Top Section: Vehicle + Result ---
        top_frame = ttk.Frame(parent)
        top_frame.pack(fill=tk.X, pady=(0, 10))

        # Vehicle Config (Left)
        veh_group = ttk.LabelFrame(top_frame, text="Vehicle Settings", padding="5")
        veh_group.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        ttk.Label(veh_group, text="Vehicle Type:").grid(row=0, column=0, sticky=tk.W)
        self.vehicle_var = tk.StringVar(value="Large Cart")
        self.vehicle_combo = ttk.Combobox(veh_group, textvariable=self.vehicle_var,
                                          values=list(self.calculator.vehicles.keys()), state="readonly", width=15)
        self.vehicle_combo.grid(row=0, column=1, padx=5)
        self.vehicle_combo.bind("<<ComboboxSelected>>", self.update_result)

        ttk.Label(veh_group, text="Rarity:").grid(row=1, column=0, sticky=tk.W)
        self.rarity_var = tk.StringVar(value=RARITY_NAMES[0])
        rarity_combo = ttk.Combobox(veh_group, textvariable=self.rarity_var,
                                    values=list(RARITY_NAMES), state="readonly", width=10)
        rarity_combo.grid(row=1, column=1, padx=5, sticky=tk.W)
        rarity_combo.bind("<<ComboboxSelected>>", self.update_result)

        ttk.Label(veh_group, text="Rune:").grid(row=2, column=0, sticky=tk.W)
        self.rune_var = tk.StringVar(value="None")
        rune_combo = ttk.Combobox(veh_group, textvariable=self.rune_var,
                                  values=["None", "5%", "7.5%", "10%"], state="readonly", width=10)
        rune_combo.grid(row=2, column=1, padx=5, sticky=tk.W)
        rune_combo.bind("<<ComboboxSelected>>", self.update_result)

        # Result Display (Right)
        res_group = ttk.LabelFrame(top_frame, text="Result", padding="5")
        res_group.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        self.result_var = tk.StringVar(value="0.00 km/h")
        self.result_label = ttk.Label(res_group, textvariable=self.result_var, font=("Arial", 24, "bold"))
        self.result_label.pack(expand=True)
        
        self.details_var = tk.StringVar(value="Details...")
        self.details_label = ttk.Label(res_group, textvariable=self.details_var, font=("Arial", 9))
        self.details_label.pack()
        
        self.threshold_var = tk.StringVar(value="")
        self.threshold_label = ttk.Label(res_group, textvariable=self.threshold_var, font=("Arial", 8), foreground="blue")
        self.threshold_label.pack()

        # --- Bottom Section: Animals Grid ---
        animals_group = ttk.LabelFrame(parent, text="Draft Animals", padding="5")
        animals_group.pack(fill=tk.BOTH, expand=True)

        # Create 4 slots
        for i in range(4):
            af = AnimalFrame(animals_group, i, self)
            r = i // 2
            c = i % 2
            af.grid(row=r, column=c, padx=5, pady=5, sticky=tk.NSEW)
            af.apply_shoe_state()
            self.animal_frames.append(af)
            
        # Configure grid weights
        animals_group.columnconfigure(0, weight=1)
        animals_group.columnconfigure(1, weight=1)
        animals_group.rowconfigure(0, weight=1)
        animals_group.rowconfigure(1, weight=1)
    
    def setup_settings_tab(self, parent):
        """Settings tab - edit every parameter"""
        
        # Scrollable frame
        canvas = tk.Canvas(parent)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Sekcja 1: Animal Strength
        strength_group = ttk.LabelFrame(scrollable_frame, text="Animal Strength (Default Values)", padding="10")
        strength_group.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Label(strength_group, text="Animal", font=("Arial", 9, "bold")).grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        ttk.Label(strength_group, text="Strength", font=("Arial", 9, "bold")).grid(row=0, column=1, padx=5, pady=2)
        
        self.strength_entries = {}
        row = 1
        for animal, strength in self.settings["animal_strength"].items():
            ttk.Label(strength_group, text=animal).grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
            
            var = tk.DoubleVar(value=strength)
            entry = ttk.Entry(strength_group, textvariable=var, width=10)
            entry.grid(row=row, column=1, padx=5, pady=2)
            
            # Update settings dict when changed
            var.trace_add("write", lambda *args, a=animal, v=var: self.update_strength_setting(a, v))
            self.strength_entries[animal] = var
            row += 1
        
        # Sekcja 2: Trait Speed Bonuses
        trait_group = ttk.LabelFrame(scrollable_frame, text="Trait Speed Bonuses", padding="10")
        trait_group.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Label(trait_group, text="Trait", font=("Arial", 9, "bold")).grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        ttk.Label(trait_group, text="Bonus", font=("Arial", 9, "bold")).grid(row=0, column=1, padx=5, pady=2)
        ttk.Label(trait_group, text="Description", font=("Arial", 9, "bold")).grid(row=0, column=2, padx=5, pady=2, sticky=tk.W)
        
        trait_labels = {
            "color": ("Ebony Black / Molten", "Still active in official!"),
            "stronger": ("Stronger than normal", "RARE - STRONGER bit 41. +0.2, the second best Draft trait, and it costs 0 points"),
            "nimble": ("More nimble", "RARE - MAXSLOPE bit 42. No increase in max speed (measured 2026-12-20). Raises the slope limit 40 -> 43, but only if EVERY animal on the vehicle has it"),
            "strong_legs_new": ("Strong legs", "EXTRA_CARRY bit 48. Measured +0.15"),
            "strong_body": ("Strong body", "STRONG bit 3. Measured +0.15"),
            "carry_more": ("Carry more", "PACK bit 5. Measured +0.25, the strongest Draft trait"),
            "easy_on_gear": ("Easy on gear", "EASY_GEAR bit 50. Measured 2026-12-19: no increase in max speed. Probably equipment wear only")
        }
        
        self.trait_entries = {}
        row = 1
        for trait_key, (label, desc) in trait_labels.items():
            ttk.Label(trait_group, text=label).grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
            
            var = tk.DoubleVar(value=self.settings["trait_bonuses"][trait_key])
            entry = ttk.Entry(trait_group, textvariable=var, width=10)
            entry.grid(row=row, column=1, padx=5, pady=2)
            
            ttk.Label(trait_group, text=desc, foreground="gray").grid(row=row, column=2, padx=5, pady=2, sticky=tk.W)
            
            # Update settings dict when changed
            var.trace_add("write", lambda *args, t=trait_key, v=var: self.update_trait_setting(t, v))
            self.trait_entries[trait_key] = var
            row += 1
        
        # Reset button
        reset_btn = ttk.Button(scrollable_frame, text="Reset to Defaults", command=self.reset_settings)
        reset_btn.pack(pady=10)
    
    def update_strength_setting(self, animal, var):
        """Update animal strength in settings dict"""
        try:
            self.settings["animal_strength"][animal] = var.get()
            self.save_settings()  # Auto-save
        except tk.TclError:
            pass
    
    def update_trait_setting(self, trait, var):
        """Update trait bonus in settings dict"""
        try:
            self.settings["trait_bonuses"][trait] = var.get()
            self.save_settings()  # Auto-save
            for af in self.animal_frames:
                af.apply_trait_states()
            self.update_result()
        except tk.TclError:
            pass
    
    def reset_settings(self):
        """Reset all settings to defaults"""
        # Single source of truth: the measured defaults defined in __init__.
        defaults = copy.deepcopy(self.default_settings)
        
        for animal, strength in defaults["animal_strength"].items():
            self.strength_entries[animal].set(strength)
        
        for trait, bonus in defaults["trait_bonuses"].items():
            self.trait_entries[trait].set(bonus)
        
        self.save_settings()  # Save after reset


    def update_result(self, *args):
        try:
            v_name = self.vehicle_var.get()
            vehicle = self.calculator.vehicles.get(v_name)
            
            # Only as many slots as the vehicle can hitch; the rest are greyed out.
            hitch_slots = vehicle.max_animals if vehicle else len(self.animal_frames)
            for i, af in enumerate(self.animal_frames):
                af.set_slot_available(i < hitch_slots)

            creatures = []
            active_count = 0
            for af in self.animal_frames:
                cfg = af.get_config()
                if cfg:
                    creatures.append(cfg)
                    active_count += 1
                    
            rarity = rarity_level(self.rarity_var.get())
            
            # Parse rune bonus
            rune_str = self.rune_var.get()
            rune_bonus = 0.0
            if rune_str == "5%":
                rune_bonus = 0.05
            elif rune_str == "7.5%":
                rune_bonus = 0.075
            elif rune_str == "10%":
                rune_bonus = 0.10
            
            if vehicle:
                raw_speed, steps, quantized_speed = self.calculator.calculate_max_speed(
                    vehicle, creatures, rarity, rune_bonus, self.settings["trait_bonuses"]
                )
                max_animals = vehicle.max_animals

                # The game shows enchant power floored, so the real power is in [shown, shown+1).
                # When that band straddles a step boundary, report the speed as a range.
                raw_hi, steps_hi, quant_hi = raw_speed, steps, quantized_speed
                quant_exp = quantized_speed
                if self.calculator.has_enchanted_shoes(creatures):
                    raw_hi, steps_hi, quant_hi = self.calculator.calculate_max_speed(
                        vehicle, creatures, rarity, rune_bonus, self.settings["trait_bonuses"],
                        enchant_offset=0.999999
                    )
                    # Each hidden fraction is somewhere in [0, 1), so +0.5 per shoe is the
                    # expected case; the ends of the range need every shoe to land at an extreme.
                    _, _, quant_exp = self.calculator.calculate_max_speed(
                        vehicle, creatures, rarity, rune_bonus, self.settings["trait_bonuses"],
                        enchant_offset=0.5
                    )

                if steps_hi != steps:
                    self.result_var.set(
                        f"{quantized_speed:.2f} - {quant_hi:.2f} km/h  (expected {quant_exp:.2f})"
                    )
                    self.details_var.set(
                        f"Raw: {raw_speed:.2f}-{raw_hi:.2f} | Steps: {steps} or {steps_hi}"
                        f" | Animals: {active_count}/{max_animals}"
                        f" | range because the game shows enchant power rounded down;"
                        f" expected value assumes +0.5 power per enchanted shoe"
                    )
                else:
                    self.result_var.set(f"{quantized_speed:.2f} km/h")
                    cap = f" (client cap {CLIENT_MAX_STEPS})" if steps > CLIENT_MAX_STEPS else ""
                    self.details_var.set(
                        f"Raw: {raw_speed:.2f} | Steps: {steps}{cap} | Animals: {active_count}/{max_animals}"
                    )

                # Calculate next threshold
                if steps < CLIENT_MAX_STEPS:
                    next_step = steps + 1
                    raw_needed = next_step
                    raw_deficit = raw_needed - raw_speed
                    
                    if raw_deficit > 0:
                        # Find animals that CAN wear shoes (Horse/Hell Horse/Unicorn/Donkey/Mule)
                        animals_that_can_wear_shoes = [c for c in creatures if can_wear_shoes(c.name)]
                        
                        if len(animals_that_can_wear_shoes) > 0:
                            # Calculate contribution per QL/WoA point PER SHOE
                            # Adding 1 point of QL/WoA to ONE shoe = 1/2000 to mount_speed_mod for that animal
                            # Formula: (animal.strength / (max_animals * 10)) * (1.0/2000.0) * 10.0 * vehicle.base_speed
                            
                            # We want to know: how many TOTAL points to add across ALL shoes of ALL animals
                            # So we calculate contribution per 1 point on 1 shoe, then divide deficit by that
                            
                            # Average contribution per point per shoe (we'll distribute evenly)
                            total_contribution_per_point_per_shoe = 0
                            for animal in animals_that_can_wear_shoes:
                                # One point on one shoe of this animal contributes:
                                contribution = (animal.strength / (max_animals * 10)) * (1.0/2000.0) * 10.0 * vehicle.base_speed
                                total_contribution_per_point_per_shoe += contribution
                            
                            # Average per shoe (assuming we distribute points evenly)
                            avg_contribution_per_shoe = total_contribution_per_point_per_shoe / len(animals_that_can_wear_shoes)
                            
                            if avg_contribution_per_shoe > 0:
                                # How many total points needed across all shoes
                                points_needed_total = raw_deficit / avg_contribution_per_shoe
                                
                                # Check if achievable with shoes alone
                                # Calculate current QL+WoA sum and max possible
                                current_sum = 0
                                for animal in animals_that_can_wear_shoes:
                                    if animal.shoes:
                                        for shoe in animal.shoes:
                                            current_sum += shoe.ql + shoe.woa
                                
                                # Max: each animal has 4 shoes, each can be 100 QL + 110 WoA = 210
                                max_possible_sum = len(animals_that_can_wear_shoes) * 4 * 210
                                
                                if current_sum + points_needed_total <= max_possible_sum:
                                    # Show how many points TOTAL to add
                                    self.threshold_var.set(f"to next step add {points_needed_total:.0f} QL/enchant total")
                                else:
                                    # Not achievable with shoes alone
                                    self.threshold_var.set(f"to next step requires better rune/rarity/animals (need {points_needed_total:.0f} QL/enchant, max {max_possible_sum - current_sum:.0f})")
                            else:
                                self.threshold_var.set("")
                        else:
                            # Animals can't wear shoes (Bison/Cow/Bear) - don't show anything
                            self.threshold_var.set("")
                    else:
                        self.threshold_var.set("")
                else:
                    self.threshold_var.set(f"Max speed ({CLIENT_MAX_STEPS} steps = 56.16 km/h, client limit)")
            else:
                 self.result_var.set("Error")
                 self.details_var.set("Invalid Vehicle")
                 
        except Exception as e:
            self.result_var.set("Error")
            self.details_var.set(f"Error: {e}")
            print(e)

if __name__ == "__main__":
    app = CalculatorApp()
    app.mainloop()
