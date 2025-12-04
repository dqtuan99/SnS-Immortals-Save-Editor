# Gladiator Save Editor (YAML Edition)

A comprehensive save file editor for Gladiator Manager (Godot Engine 3.5.3), written in Python. This tool allows you to modify character stats, inventory, and equipped gear by parsing and reconstructing the game's encrypted `.dat` save files.

## Features

### Character Management
*   **Edit Core Stats:** Modify Strength, Agility, Intellect, Vitality, Attack, Defence, Stamina, and Charisma.
*   **Character Details:** Change Character Name, Level, Experience, and Gold.
*   **Stat Allocator:** A dedicated "Re-Spec" window to distribute stat points with validation logic.
    *   *Supports Shift+Click for +/- 10 increments.*
    *   *Supports Click & Hold for rapid modification.*

### Inventory & Equipment
*   **Paper Doll Editor:** Visual interface to equip items into specific slots (Head, Shoulders, Torso, Weapon, etc.).
*   **Inventory Management:** View and modify items currently in your inventory.
*   **Item Editing:**
    *   Change Item Level and Rarity.
    *   Modify Item Affixes (Prefix/Suffix) and Runes.
    *   Adjust Alignment values.
*   **Utilities:** "Wipe Inventory" function to clear all items.

### Technical Features
*   **Godot Binary Parsing:** Fully decrypts (AES) and decompresses (zlib) Godot 3.x binary save files.
*   **YAML Export:** Includes a "Open YAML" debug feature to dump the parsed save data into a readable YAML format for manual inspection.
*   **Safe Type Handling:** Preserves specific Godot number types (Float32/64, Int32/64) during the edit process to prevent game crashes.

## Requirements

*   Python 3.x
*   **Dependencies:**
    *   `pyyaml`
    *   `pycryptodome`
```
pip install pyyaml pycryptodome
```
## Usage

1.  **Launch the Editor:**
    ```
    python godot_save_editor.py
    ```
2.  **Load File:** Click **"Load .dat File"** and select your game save (typically located in your AppData or game directory).
3.  **Edit:**
    *   Use the **Character Sheet** tab to edit raw stats and currency.
    *   Use the **Equipped Gear** tab to change your active loadout.
4.  **Save:** Click **"Save / Pack .dat File"** to overwrite your save file with the changes.

## Building from Source

To create a standalone executable (`.exe`) that does not require Python to be installed on the target machine, use **PyInstaller**.

Run the following command in your terminal:

    pyinstaller --noconsole --onefile --clean --name "GladiatorSaveEditor" --hidden-import=godot_io --hidden-import=godot_types_yaml --hidden-import=gladiator_data --hidden-import=editor_gui_base --hidden-import=editor_windows --hidden-import=editor_utils godot_save_editor.py


### Build Flags Explanation:
*   `--noconsole`: Suppresses the command prompt window (GUI only).
*   `--onefile`: Bundles everything into a single `.exe` file.
*   `--clean`: Cleans PyInstaller cache before building.
*   `--hidden-import`: Forces PyInstaller to include specific custom modules that might not be automatically detected (`godot_io`, `godot_types_yaml`, `gladiator_data`, etc.).

## Project Structure

*   `godot_save_editor.py`: Main application entry point and GUI implementation.
*   `godot_io.py`: Handles encryption, compression, and binary parsing of Godot formats.
*   `gladiator_data.py`: Contains game-specific data definitions (Stat keys, Class bonuses, Item blueprints).
*   `godot_types_yaml.py`: Custom classes to handle YAML serialization of specific numeric types.

