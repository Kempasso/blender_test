import bpy
import sys
import os

# ------------------------------------------------------------
# Parse CLI args: blender ... -- input.fbx output.glb
# ------------------------------------------------------------

argv = sys.argv
argv = argv[argv.index("--") + 1:]

src_fbx = os.path.abspath(argv[0])
dst_glb = os.path.abspath(argv[1])

fbx_dir = os.path.dirname(src_fbx)

print("FBX:", src_fbx)
print("OUT:", dst_glb)

# ------------------------------------------------------------
# Utility: load texture file if exists
# ------------------------------------------------------------

def find_texture(dir_path, keywords):
    """
    Try to find a texture file inside same folder (or subfolders)
    by keywords ['albedo', 'diffuse', ...].
    """
    keywords = [k.lower() for k in keywords]
    exts = (".png", ".jpg", ".jpeg", ".tga")

    for root, dirs, files in os.walk(dir_path):
        print(f"Root dir: {root}")
        print(f"Dirs: {dirs}")
        print(f"Files: {files}")
        for fname in files:
            print(f"File: {fname}")
            low = fname.lower()
            print(low)
            if low.endswith(exts):
                if any(k in low for k in keywords):
                    return os.path.join(root, fname)

    return None


def load_tex_node(node_tree, keywords, label="Texture"):
    """
    Creates ShaderNodeTexImage and loads texture automatically.
    """
    print(f"Node tree {node_tree}")
    print(f"Keywords {keywords}")
    print(f"Label {label}")
    path = find_texture(fbx_dir, keywords)
    if not path:
        print(f"[WARN] No texture found for {keywords}")
        return None, None

    img = bpy.data.images.load(path)
    tex_node = node_tree.nodes.new("ShaderNodeTexImage")
    tex_node.label = label
    tex_node.image = img
    return tex_node, img


# ------------------------------------------------------------
# Reset Blender scene
# ------------------------------------------------------------

bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------
# Import FBX
# ------------------------------------------------------------

bpy.ops.import_scene.fbx(filepath=src_fbx)

# Apply scale transforms (FBX often imports huge)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# ------------------------------------------------------------
# MATERIAL FIXING
# Replace auto-created FBX materials with clean PBR
# ------------------------------------------------------------

for mat in bpy.data.materials:
    print(f"Fixing material: {mat.name}")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    # Remove all existing nodes
    for n in nodes:
        nodes.remove(n)

    # Create PBR stack
    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (300, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)

    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    # -------- BaseColor --------
    base_node, _ = load_tex_node(mat.node_tree, ["albedo", "basecolor", "diffuse", "color"])
    if base_node:
        base_node.location = (-300, 100)
        links.new(base_node.outputs["Color"], bsdf.inputs["Base Color"])

    # -------- Normal --------
    normal_node, _ = load_tex_node(mat.node_tree, ["normal", "nrm"])
    if normal_node:
        normal_node.location = (-600, -150)
        norm_map = nodes.new("ShaderNodeNormalMap")
        norm_map.location = (-300, -150)

        links.new(normal_node.outputs["Color"], norm_map.inputs["Color"])
        links.new(norm_map.outputs["Normal"], bsdf.inputs["Normal"])

    # -------- Roughness --------
    rough_node, _ = load_tex_node(mat.node_tree, ["rough", "roughness"])
    if rough_node:
        rough_node.location = (-300, -350)
        links.new(rough_node.outputs["Color"], bsdf.inputs["Roughness"])

    # -------- Metallic --------
    metal_node, _ = load_tex_node(mat.node_tree, ["metal", "metallic"])
    if metal_node:
        metal_node.location = (-300, -550)
        links.new(metal_node.outputs["Color"], bsdf.inputs["Metallic"])

    # -------- AO --------
    ao_node, _ = load_tex_node(mat.node_tree, ["ao", "occlusion", "ambientocclusion"])
    if ao_node:
        ao_node.location = (-300, -750)
        # AO usually needs to be baked into ORM map
        # GLTF exporter will pack this automatically if possible
        # connect AO to separate input channel:
        # not directly supported in Principled BSDF → glTF handles ORM packing internally


# ------------------------------------------------------------
# EXPORT GLB
# ------------------------------------------------------------

print("Exporting GLB...")

bpy.ops.export_scene.gltf(
    filepath=dst_glb,
    export_format="GLB",
    export_yup=True,
    export_texcoords=True,
    export_normals=True,
    export_materials="EXPORT",
    export_skins=True,
    export_morph=True,
)

print("DONE:", dst_glb)