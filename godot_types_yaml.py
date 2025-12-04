import yaml

# ===================================================================================
# CUSTOM TYPES FOR PRESERVING PRECISION
# ===================================================================================

class Float32(float):
    """Wrapper for 32-bit floats to preserve type info during serialization."""
    pass

class Float64(float):
    """Wrapper for 64-bit floats to preserve type info during serialization."""
    pass

# ===================================================================================
# YAML CONFIGURATION
# ===================================================================================

def float32_representer(dumper, data):
    return dumper.represent_scalar('!f32', str(data))

def float32_constructor(loader, node):
    return Float32(loader.construct_scalar(node))

def float64_representer(dumper, data):
    return dumper.represent_scalar('!f64', str(data))

def float64_constructor(loader, node):
    return Float64(loader.construct_scalar(node))

# Register Custom Tags
yaml.add_representer(Float32, float32_representer)
yaml.add_constructor('!f32', float32_constructor)

yaml.add_representer(Float64, float64_representer)
yaml.add_constructor('!f64', float64_constructor)

# Helper function to ensure we can dump other custom types if needed
# (Standard Python dicts/lists work automatically)
