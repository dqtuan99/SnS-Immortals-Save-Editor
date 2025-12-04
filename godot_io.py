import struct
import hashlib
import io
import zlib
from Crypto.Cipher import AES
from godot_types_yaml import Float32, Float64

# ===================================================================================
# CORE LOGIC (Encryption/Decryption & Serialization)
# ===================================================================================

PASSWORD = "Talisman"
TYPE_KEY = "__gtype"
VAL_KEY = "val"
INT_KEY_PREFIX = "__i:"

# Wrappers to preserve Integer Width
class Int32(int): pass
class Int64(int): pass

class GodotVariantParser:
    """Parses Godot 3.x Binary Serialization Format."""

    def decode_variant(self, f):
        type_bytes = f.read(4)
        if not type_bytes: return None
        type_int = struct.unpack("<I", type_bytes)[0]
        variant_type = type_int & 0xFF

        if variant_type == 0: # NIL
            return None
        elif variant_type == 1: # BOOL
            return struct.unpack("<I", f.read(4))[0] != 0
        elif variant_type == 2: # INT
            is64 = (type_int >> 16) & 1
            if is64:
                return Int64(struct.unpack("<q", f.read(8))[0])
            else:
                return Int32(struct.unpack("<i", f.read(4))[0])
        elif variant_type == 3: # FLOAT
            is64 = (type_int >> 16) & 1
            if is64:
                return Float64(struct.unpack("<d", f.read(8))[0])
            else:
                return Float32(struct.unpack("<f", f.read(4))[0])
        elif variant_type == 4: # STRING
            length = struct.unpack("<I", f.read(4))[0]
            if length == 0: return ""
            string_data = f.read(length)
            if length % 4: f.read(4 - (length % 4))
            return string_data.decode('utf-8', errors='ignore')
        elif variant_type == 5: # VECTOR2
            return {TYPE_KEY: 'Vector2', VAL_KEY: (struct.unpack("<f", f.read(4))[0], struct.unpack("<f", f.read(4))[0])}
        elif variant_type == 7: # VECTOR3
            return {TYPE_KEY: 'Vector3', VAL_KEY: [struct.unpack("<f", f.read(4))[0] for _ in range(3)]}
        elif variant_type == 14: # COLOR
            return {TYPE_KEY: 'Color', VAL_KEY: [struct.unpack("<f", f.read(4))[0] for _ in range(4)]}
        elif variant_type == 18: # DICTIONARY
            # Mask size (ignore high bit for reading)
            size = struct.unpack("<I", f.read(4))[0] & 0x7FFFFFFF
            data = {}
            for _ in range(size):
                key = self.decode_variant(f)
                val = self.decode_variant(f)
                if isinstance(key, int):
                    key = f"{INT_KEY_PREFIX}{key}"
                elif not isinstance(key, str):
                    key = str(key)
                data[key] = val
            return data
        elif variant_type == 19: # ARRAY
            # Mask size
            size = struct.unpack("<I", f.read(4))[0] & 0x7FFFFFFF
            data = []
            for _ in range(size):
                data.append(self.decode_variant(f))
            return data
        else:
            raise ValueError(f"Unknown Variant Type {variant_type} at offset {f.tell()-4}")

class GodotVariantWriter:
    """Encodes Python Objects back to Godot 3.x Binary Format."""

    def encode_variant(self, data):
        if data is None:
            return struct.pack("<I", 0)
        elif isinstance(data, bool):
            return struct.pack("<I", 1) + struct.pack("<I", 1 if data else 0)
        
        # STRICT INT HANDLING
        elif isinstance(data, Int64):
            return struct.pack("<I", 2 | (1 << 16)) + struct.pack("<q", data)
        elif isinstance(data, Int32):
            return struct.pack("<I", 2) + struct.pack("<i", data)
        elif isinstance(data, int):
            # Fallback for new data (not read from file)
            if -2.147483648e+09 <= data <= 2.147483647e+09:
                return struct.pack("<I", 2) + struct.pack("<i", data)
            else:
                return struct.pack("<I", 2 | (1 << 16)) + struct.pack("<q", data)
        
        # STRICT FLOAT HANDLING
        elif isinstance(data, Float32):
            return struct.pack("<I", 3) + struct.pack("<f", data)
        elif isinstance(data, Float64):
            return struct.pack("<I", 3 | (1 << 16)) + struct.pack("<d", data)
        elif isinstance(data, float):
            return struct.pack("<I", 3 | (1 << 16)) + struct.pack("<d", data)

        elif isinstance(data, str):
            bstr = data.encode('utf-8')
            l = len(bstr)
            out = struct.pack("<I", 4) + struct.pack("<I", l) + bstr
            if l % 4: out += b'\x00' * (4 - (l % 4))
            return out
        elif isinstance(data, list):
            out = struct.pack("<I", 19) + struct.pack("<I", len(data) & 0x7FFFFFFF)
            for item in data:
                out += self.encode_variant(item)
            return out
        elif isinstance(data, dict):
            if TYPE_KEY in data:
                t = data[TYPE_KEY]
                vals = data[VAL_KEY]
                if t == 'Vector2':
                    return struct.pack("<I", 5) + struct.pack("<f", vals[0]) + struct.pack("<f", vals[1])
                if t == 'Vector3':
                    return struct.pack("<I", 7) + b''.join([struct.pack("<f", x) for x in vals])
                if t == 'Color':
                    return struct.pack("<I", 14) + b''.join([struct.pack("<f", x) for x in vals])

            out = struct.pack("<I", 18) + struct.pack("<I", len(data) & 0x7FFFFFFF)
            for k, v in data.items():
                if k.startswith(INT_KEY_PREFIX):
                    try:
                        out += self.encode_variant(int(k[len(INT_KEY_PREFIX):]))
                    except:
                        out += self.encode_variant(k)
                else:
                    out += self.encode_variant(k)
                out += self.encode_variant(v)
            return out
        else:
            raise ValueError(f"Cannot serialize type {type(data)}")

def get_key(password):
    m = hashlib.md5()
    m.update(password.encode('utf-8'))
    return m.hexdigest().encode('utf-8')

def load_dat_file(path):
    key = get_key(PASSWORD)
    try:
        with open(path, "rb") as f:
            if f.read(4) != b'GDEC':
                raise ValueError("Not a GDEC file.")
            mode = struct.unpack("<I", f.read(4))[0]
            f.read(16) # Skip MD5
            plaintext_size = struct.unpack("<Q", f.read(8))[0]
            
            padded_read_size = plaintext_size + (16 - (plaintext_size % 16)) % 16
            encrypted_body = f.read(padded_read_size)
            
            cipher = AES.new(key, AES.MODE_ECB)
            decrypted_padded = cipher.decrypt(encrypted_body)
            decrypted_data = decrypted_padded[:plaintext_size]
            
            parser = GodotVariantParser()
            with io.BytesIO(decrypted_data) as f_mem:
                # HEADER LOGIC CHANGE:
                # The first 4 bytes are the size of the data that follows.
                # expected_len = struct.unpack("<I", f_mem.read(4))[0]
                
                # We can verify it, but for loading we largely trust the file if it parses
                # You could add: if expected_len != len(decrypted_data) - 4: print("Warning...")
                
                parsed_data = parser.decode_variant(f_mem)
            
            return parsed_data, mode
    except Exception as e:
        raise e

def save_dat_file(data, mode, output_path):
    key = get_key(PASSWORD)
    writer = GodotVariantWriter()
    
    variant_body = writer.encode_variant(data)
    
    # ==============================================================================
    # CRITICAL FIX: HEADER IS BODY LENGTH, NOT CRC32
    # ==============================================================================
    # Old Code: new_crc32_header = zlib.crc32(variant_body)
    
    new_header_val = len(variant_body)
    final_plaintext = struct.pack("<I", new_header_val) + variant_body
    # ==============================================================================
    
    plaintext_size = len(final_plaintext)
    pad_amount = (16 - (plaintext_size % 16)) % 16
    padded_data = final_plaintext + b'\x00' * pad_amount
    
    m = hashlib.md5()
    m.update(final_plaintext)
    new_md5 = m.digest()
    
    cipher = AES.new(key, AES.MODE_ECB)
    encrypted_data = cipher.encrypt(padded_data)
    
    with open(output_path, "wb") as f:
        f.write(b'GDEC')
        f.write(struct.pack("<I", mode))
        f.write(new_md5)
        f.write(struct.pack("<Q", plaintext_size))
        f.write(encrypted_data)
