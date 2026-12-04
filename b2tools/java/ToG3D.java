import ctrmap.formats.ntr.nitrowriter.common.NNSWriterLogger;
import ctrmap.formats.ntr.nitrowriter.nsbca.NSBCAExportSettings;
import ctrmap.formats.ntr.nitrowriter.nsbca.NSBCAWriter;
import ctrmap.formats.ntr.nitrowriter.nsbmd.NSBMDExportSettings;
import ctrmap.formats.ntr.nitrowriter.nsbmd.NSBMDWriter;
import ctrmap.formats.ntr.nitrowriter.nsbta.NSBTAWriter;
import ctrmap.formats.ntr.nitrowriter.nsbtx.NSBTXWriter;
import ctrmap.formats.ntr.nitrowriter.common.resources.NNSPatriciaTreeWriter;
import ctrmap.formats.ntr.nitrowriter.common.resources.PatriciaTreeNode;
import ctrmap.renderer.scene.animation.KeyFrame;
import ctrmap.renderer.scene.animation.KeyFrameList;
import ctrmap.renderer.scene.animation.material.MatAnimBoneTransform;
import ctrmap.renderer.scene.animation.material.MaterialAnimation;
import ctrmap.renderer.scene.animation.skeletal.SkeletalAnimation;
import ctrmap.renderer.scene.animation.skeletal.SkeletalBoneTransform;
import ctrmap.renderer.scene.model.Joint;
import ctrmap.renderer.scene.model.Mesh;
import ctrmap.renderer.scene.model.Model;
import ctrmap.renderer.scene.model.PrimitiveType;
import ctrmap.renderer.scene.model.Skeleton;
import ctrmap.renderer.scene.model.Vertex;
import ctrmap.renderer.scene.model.draw.vtxlist.VertexArrayList;
import ctrmap.renderer.scene.texturing.Material;
import ctrmap.renderer.scene.texturing.MaterialParams;
import ctrmap.renderer.scene.texturing.Texture;
import ctrmap.renderer.scene.texturing.TextureMapper;
import ctrmap.renderer.scenegraph.G3DResource;
import ctrmap.renderer.util.MaterialProcessor;
import ctrmap.renderer.util.texture.TextureConverter;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.File;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import xstandard.math.vec.RGBA;
import xstandard.math.vec.Vec2f;
import xstandard.math.vec.Vec3f;

/**
 * The 3D scenes' models and motions (b2tools/rayquaza3d/export_ds.py: its docstring is the input format) -> the DS's
 * own NITRO G3D files, with CTRMapV's writers (no Nintendo SDK tools), like ToNsbmd.java.
 *
 *   javac -cp tools/CTRMap.jar:tools/ctrmap-plugins/CTRMapV-1.4.1.jar -d work/java b2tools/java/ToG3D.java
 *   java -Djava.awt.headless=true -cp work/java:tools/CTRMap.jar:tools/ctrmap-plugins/CTRMapV-1.4.1.jar \
 *        ToG3D [--step 1|2|4] [--step-tol UNITS] [--trim] [--lights MASK] MODEL.json OUT_DIR
 *        ToG3D --textures MANIFEST.json OUT_DIR        only OUT_DIR/NAME.nsbtx (BTX0): the manifest's textures
 *
 * Writes OUT_DIR/NAME.nsbmd (the model with its textures inside, rigid skin, normals for the DS's own lighting),
 * OUT_DIR/NAME.mat.json (where each material's words are in that file, below) and
 * one OUT_DIR/NAME__ANIM.nsbca per animation in the manifest. An optional "tex_anims" list in the manifest
 * ([{name, frames, material, tu:[...], tv:[...]}], texture translation a frame in texture widths/heights) gives
 * NAME__ANIM.nsbta files, an optional "vis_anims" list ([{name, frames, visible:{joint:[0/1 a frame]}}]) NAME__ANIM.nsbva.
 * b2tools/g3d_roundtrip.py reads the files back and compares them with the exporter's check frames.
 *
 * The model. The exporter's skeleton is flat: joint 0 "root" (never moves) and under it the manifest's joints in the
 * manifest's order (NSBMD node i + 1 = manifest joint i), each with an identity rest pose, so the vertices stay in the
 * model's own bind space and a joint's animated matrix is the whole skin matrix. One mesh a material; CTRMapV splits
 * them into display lists by joint and makes triangle strips. The DS draws a vertex as stack[joint] * posScale * v.
 * Materials (as the exporter writes them): opaque, back faces culled, lit by the light mask (--lights, default 0xF = all four DS lights: the scene
 * must set the lights it does not use to black), diffuse white, ambient and emission black (the preview's ambient
 * term is a constant colour: the scene sets it as the material's emission at run time), textures repeat.
 * CTRMapV picks each texture's format from its colours (4 / 16 / 256-colour palette), its palette is NAME_pl.
 *
 * More kinds of material and texture (all keys optional; a manifest with none of them gives the bytes above):
 *   model     "embed_textures": false   no TEX0 block in the NSBMD. The materials still name their texture and palette
 *                                       (NNS binds them to another resource's TEX0 by name: ToG3D --textures writes
 *                                       one), and "textures" must still list them (a material stores its texture's size).
 *   texture   "format": palette4 | palette16 | palette256 | a3i5 | a5i3
 *             "transparent0": true      palette formats: colour 0 is the transparent one. Every pixel with alpha < 128
 *                                       gets index 0, no other pixel does, and bit 29 of the texture's TEX0 parameter
 *                                       word is set (NNS ORs that word into the material's when it binds the texture).
 *             a3i5 / a5i3: alpha -> round(a * 7 / 255) / round(a * 31 / 255) (8 / 32 levels), up to 32 / 8 colours;
 *             a pixel at level 0 is index 0. Colours are 5 bits a channel (the PNG's 8 bits >> 3) everywhere.
 *             Nothing is dithered or reduced: a PNG with more colours than its format holds (one fewer with
 *             transparent0), or with pixels under alpha 128 in a palette format without transparent0, is an error.
 *             A file with any texture that has transparent0 or a format other than palette16 / palette256, or with
 *             embed_textures false, gets its TEX0 block from this file (writeTex0: every listed texture in the
 *             manifest's order, used by a material or not; a palette's colours in order of first use, row by row,
 *             after the transparent colour 0); CTRMapV still writes the MDL0 block (its 16-byte signature after the
 *             last block is not kept). A texture's name has at most 13 characters (its palette is NAME_pl).
 *   material  "mode": "opaque" | "clip" | "blend"   clip = opaque polygons with a transparent0 texture (checked);
 *                                       blend = translucent polygons, "alpha": 1..30 (polygon attribute bits 16-20;
 *                                       opaque and clip are 31)
 *             "cull": back | front | none   as before (none: bits 6 and 7 both set, both faces drawn)
 *             "lit": false              light mask 0, no normals in the display lists (with a normal the DS would
 *                                       replace the colour by the lighting result, which is the emission alone with
 *                                       no light on) and the constant vertex colour "colour": [r, g, b] (0..1, default
 *                                       white, 5 bits a channel) as the diffuse colour with bit 15 (set vertex colour)
 *                                       of DIF_AMB. Black 2's own unlit materials are this (light mask 0, bit 15, no
 *                                       normals; most of them also have vertex colours in the display list).
 *             "lights": 0..15           this material's light mask (lit materials; instead of --lights)
 *             "emission": [r, g, b]     0..1, 5 bits a channel, bits 16-30 of SPE_EMI
 *             "wrap": "repeat" | "clamp"   both axes (texImageParam bits 16 and 17; default repeat)
 *             "polygon_id": 0..63       polygon attribute bits 24-29
 *   The material flag word keeps CTRMapV's 0x1FCF: DIFFUSE, AMBIENT, VTXCOLOR, SPECULAR, EMISSION and SHININESS
 *   (0x7C0 | 0x800) are all set, which in NNS G3D means the material's own DIF_AMB and SPE_EMI words are sent whole,
 *   nothing from the global material colours (Black 2's own materials have 0x1FCE and the like: the same six bits).
 *
 * NAME.mat.json: {"model", "file", "materials": [{"name", "index", "offset" (of the material's record),
 *   "diffAmb" | "specEmi" | "polyAttr" | "polyAttrMask" | "texImageParam" | "flag": {"offset", "size", "value"}}]}:
 *   offsets from the start of NAME.nsbmd, little-endian, size 4 (flag: 2); emission is bits 16-30 of specEmi. The
 *   offsets are found in the finished file and the file is read back from disk and compared before this is written.
 *   "index" is the material's index in the file: CTRMapV writes the materials in the order of their names, not the
 *   manifest's.
 *
 * The motion. Every joint has a key on every frame (NSBCAExportSettings.forceTargetAllJoints keeps the root too).
 * CTRMapV's generic animation holds rotations as Euler angles (its frame's matrix is Rz * Ry * Rx), so the
 * exporter's matrices are decomposed that way here; the NSBCA itself stores a 3x3 matrix a frame again.
 *
 * --step. CTRMapV's NSBCA writer has no frame step (NNSAnimExportSettingsBase.sampleRate / bakeRate are constants,
 * 30 / 1: one stored value a frame). The NSBCA format has one: a track can hold every 2nd or 4th frame and NNS G3D
 * interpolates between them (rotations by blending the two matrices). With --step 2 or 4 this converter therefore
 * writes the animation data itself (writeJnt0 below: the layout CTRMapV writes and Black 2's own stepped files have,
 * values rounded to nearest); the file header, block header and name dictionary are still CTRMapV's. Step 1 files are
 * CTRMapV's bytes untouched (--own-jnt0 writes step 1 with writeJnt0 too, to compare the two).
 * A stepped track is only right where the motion between two stored frames is close to a straight blend. The flat
 * skeleton makes that worse than usual (NNS renormalises the blended rotation but blends the translation linearly; with
 * the pivot far from the model's origin the two no longer agree), and a jump (a cut inside a shot) is smeared over
 * the frames between. --step-tol UNITS therefore picks the step per joint: the largest of 4 / 2 / 1 (not over --step)
 * that keeps the corners of the joint's vertices' box within UNITS (scene units) of the true pose on every shown frame.
 *
 * --trim writes only the frames from the model's first shown frame to its last (the manifest's "visible" list): the
 * frames before and after hold a copy of a pose nobody sees. The scene must then set the animation's frame to
 * shot frame - first (printed, and g3d_roundtrip.py prints it per shot). Without --trim an animation has the shot's
 * frame count and the shot's frame numbers.
 *
 * NSBVA: CTRMapV 1.4.1's writer throws on every animation (NodeVisibilityTrack fills frameCount + 1 values into
 * frameCount), so writeNsbva below writes the file; the layout is checked against Black 2's 39 own NSBVA files.
 * The model has one NODE render command (the root), so only "root" in a vis_anims entry hides anything: the whole
 * model. NSBTA: CTRMapV's writer; the translation is stored in texture widths / heights as given.
 */
public class ToG3D {
    static boolean ownJnt0 = false, trim = false, ownTex0 = false, texturesOnly = false;
    static double stepTol = -1;                                             // < 0: every joint at --step

    public static void main(String[] a) throws Exception {
        int step = 1, lights = 0xF;
        List<String> rest = new ArrayList<>();
        for (int i = 0; i < a.length; i++) {
            if (a[i].equals("--step")) step = Integer.parseInt(a[++i]);
            else if (a[i].equals("--lights")) lights = Integer.decode(a[++i]);
            else if (a[i].equals("--step-tol")) stepTol = Double.parseDouble(a[++i]);
            else if (a[i].equals("--trim")) trim = true;
            else if (a[i].equals("--own-jnt0")) ownJnt0 = true;             // step 1 with this file's writer too (a test of it)
            else if (a[i].equals("--own-tex0")) ownTex0 = true;             // every TEX0 with this file's writer (a test of it)
            else if (a[i].equals("--textures")) texturesOnly = true;
            else rest.add(a[i]);
        }
        if (rest.size() != 2 || (step != 1 && step != 2 && step != 4)) {
            System.err.println("usage: ToG3D [--step 1|2|4] [--step-tol UNITS] [--trim] [--lights MASK] MODEL.json OUT_DIR\n"
                               + "       ToG3D --textures MANIFEST.json OUT_DIR");
            System.exit(2);
        }
        try {
            if (texturesOnly) textures(rest.get(0), rest.get(1));
            else convert(rest.get(0), rest.get(1), step, lights & 0xF);
        } catch (IllegalArgumentException e) {                              // a manifest or texture this cannot write: say why, no trace
            System.err.println("ToG3D: " + e.getMessage());
            System.exit(1);
        }
    }


    // ---- input ---------------------------------------------------------------------------------------------------
    static float[] f32(String path) throws Exception {
        ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(Paths.get(path))).order(ByteOrder.LITTLE_ENDIAN);
        float[] r = new float[b.remaining() / 4];
        b.asFloatBuffer().get(r);
        return r;
    }

    static int[] i32(String path) throws Exception {
        ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(Paths.get(path))).order(ByteOrder.LITTLE_ENDIAN);
        int[] r = new int[b.remaining() / 4];
        b.asIntBuffer().get(r);
        return r;
    }

    @SuppressWarnings("unchecked") static Map<String, Object> obj(Object o) { return (Map<String, Object>) o; }
    @SuppressWarnings("unchecked") static List<Object> arr(Object o) { return o == null ? new ArrayList<>() : (List<Object>) o; }
    static int num(Object o) { return (int) Math.round((Double) o); }

    static void name16(String what, String n) {
        if (n.getBytes(StandardCharsets.US_ASCII).length > 16) throw new IllegalArgumentException(what + " name over 16 characters: " + n);
    }

    static void convert(String jsonPath, String outDir, int step, int lights) throws Exception {
        Map<String, Object> man = obj(new Json(new String(Files.readAllBytes(Paths.get(jsonPath)), StandardCharsets.UTF_8)).value());
        String base = jsonPath.substring(0, jsonPath.length() - ".json".length());
        String name = (String) man.get("name");
        name16("model", name);
        new File(outDir).mkdirs();
        int nv = num(man.get("vertices")), nt = num(man.get("triangles"));
        float[] pos = f32(base + ".pos.f32"), nrm = f32(base + ".nrm.f32"), uv = f32(base + ".uv.f32");
        int[] vj = i32(base + ".vj.i32"), tri = i32(base + ".tri.i32"), tm = i32(base + ".tm.i32");
        if (pos.length != nv * 3 || nrm.length != nv * 3 || vj.length != nv || tri.length != nt * 3 || uv.length != nt * 6 || tm.length != nt)
            throw new IllegalArgumentException(name + ": array sizes do not match the manifest");
        List<Object> jointNames = arr(man.get("joints"));
        int nj = jointNames.size();
        // the DS matrix stack has 31 entries; NNS G3D's stored joint matrices use one each (root + joints)
        if (nj + 1 > 30) throw new IllegalArgumentException(name + ": " + nj + " joints + root do not fit the DS matrix stack");

        // ---- skeleton: root + the manifest's joints, all identity ----
        Skeleton skl = new Skeleton();
        skl.name = name;
        Joint root = new Joint();
        root.name = "root";
        root.position = new Vec3f(0, 0, 0); root.rotation = new Vec3f(0, 0, 0); root.scale = new Vec3f(1, 1, 1);
        skl.addJoint(root);
        for (Object jn : jointNames) {
            name16("joint", (String) jn);
            Joint j = new Joint();
            j.name = (String) jn;
            j.parentName = "root";
            j.position = new Vec3f(0, 0, 0); j.rotation = new Vec3f(0, 0, 0); j.scale = new Vec3f(1, 1, 1);
            skl.addJoint(j);
        }
        skl.buildTransforms();
        for (int i = 0; i < nj; i++)
            if (skl.getJointIndex((String) jointNames.get(i)) != i + 1) throw new IllegalStateException("joint order changed");

        // ---- textures and materials ----
        G3DResource res = new G3DResource();
        Model mdl = new Model();
        mdl.name = name;
        mdl.skeleton = skl;
        boolean embed = !Boolean.FALSE.equals(man.get("embed_textures"));
        // NOTE for whoever edits this: CTRMapV's NSBCA writer orders its data by the JVM's identity hashes, and every
        // class first loaded (and every first run of a string concatenation) on this thread before it moves them: same
        // motion, other bytes. So for a manifest without the new keys nothing new runs before the animations are
        // written (no new classes here: Tex is only for the files whose TEX0 is written here, the material words
        // are plain ints, the .mat.json comes last), and its files stay byte for byte what they were.
        List<Object> texMaps = arr(man.get("textures"));
        boolean ownTex = ownTex0 || !embed;                                 // this file's TEX0 (or none) instead of CTRMapV's
        for (Object to : texMaps) ownTex |= texNeedsOwn(obj(to));
        List<Tex> texs = ownTex ? texList(man) : null;
        for (int ti = 0; ti < texMaps.size(); ti++) {
            Map<String, Object> t = obj(texMaps.get(ti));
            Texture tex;
            if (ownTex) {
                // CTRMapV only needs the size and the names (for the materials); a flat opaque stand-in keeps its
                // own choice of format out of it. Its TEX0 block is replaced below.
                Tex x = texs.get(ti);
                x.encode();
                tex = TextureConverter.texFromBufferedImage(x.name, new BufferedImage(x.w, x.h, BufferedImage.TYPE_INT_RGB), false);
            } else tex = TextureConverter.readTextureFromFile(new File((String) t.get("png")));
            if (tex == null) throw new IllegalArgumentException("cannot read " + t.get("png"));
            tex.name = (String) t.get("name");
            name16("texture", tex.name);
            name16("palette", tex.name + "_pl");
            tex.metaData.putValue("IdxFormatPaletteName", tex.name + "_pl");
            // CMIFTextureFormat.REDUCED_COLOR (its ordinal): a plain palette texture by colour count. CTRMapV's
            // default (AUTO) turns a 256-colour texture into a 4x4 block-compressed one, which is lossy.
            tex.metaData.putValue("DesiredTextureFormat", Integer.valueOf(2));
            res.addTexture(tex);
        }
        List<Object> mats = arr(man.get("materials"));
        int[][] matWords = new int[mats.size()][];                          // {diffAmb, specEmi, polyAttr, repeat, lit}
        boolean[] matLit = new boolean[mats.size()];
        for (int mi = 0; mi < mats.size(); mi++) {
            Map<String, Object> m = obj(mats.get(mi));
            String cull = (String) m.get("cull");
            Material mat = new Material();
            mat.name = (String) m.get("name");
            name16("material", mat.name);
            int[] w = matWords[mi] = matWords(m, lights, texMaps);
            for (int k = 0; k < mi; k++) if (mat.name.equals(obj(mats.get(k)).get("name"))) throw new IllegalArgumentException("two materials named " + mat.name);
            matLit[mi] = w[4] != 0;
            TextureMapper tmap = new TextureMapper((String) m.get("texture"));
            tmap.mapU = w[3] != 0 ? MaterialParams.TextureWrap.REPEAT : MaterialParams.TextureWrap.CLAMP_TO_EDGE;
            tmap.mapV = tmap.mapU;
            mat.textures.add(tmap);
            mat.faceCulling = "back".equals(cull) ? MaterialParams.FaceCulling.BACK_FACE
                            : "front".equals(cull) ? MaterialParams.FaceCulling.FRONT_FACE : MaterialParams.FaceCulling.NEVER;
            if (matLit[mi]) {
                MaterialProcessor.enableFragmentLighting(mat);
                mat.lightSetIndex = 0;
            }
            mat.diffuseColor = new RGBA(255, 255, 255, 255);
            mat.ambientColor = new RGBA(0, 0, 0, 255);
            mat.specular0Color = new RGBA(0, 0, 0, 255);
            mat.emissionColor = new RGBA(0, 0, 0, 255);
            mdl.addMaterial(mat);
        }

        // ---- one mesh a material: plain triangles, one joint a vertex ----
        for (int mi = 0; mi < mats.size(); mi++) {
            List<Vertex> vs = new ArrayList<>();
            for (int t = 0; t < nt; t++) {
                if (tm[t] != mi) continue;
                for (int c = 0; c < 3; c++) {
                    int vi = tri[t * 3 + c];
                    Vertex v = new Vertex();
                    v.position = new Vec3f(pos[vi * 3], pos[vi * 3 + 1], pos[vi * 3 + 2]);
                    v.normal = new Vec3f(nrm[vi * 3], nrm[vi * 3 + 1], nrm[vi * 3 + 2]);
                    v.uv[0] = new Vec2f(uv[(t * 3 + c) * 2], uv[(t * 3 + c) * 2 + 1]);
                    v.boneIndices.add(vj[vi] + 1);
                    v.weights.add(1f);
                    vs.add(v);
                }
            }
            if (vs.isEmpty()) continue;
            Mesh mesh = new Mesh();
            mesh.name = (String) obj(mats.get(mi)).get("name");
            mesh.materialName = mesh.name;
            mesh.primitiveType = PrimitiveType.TRIS;
            mesh.useIBO = false;
            mesh.hasNormal = matLit[mi];                                    // an unlit material's colour is its DIF_AMB vertex colour: a normal would replace it
            mesh.hasUV[0] = true;
            mesh.hasBoneIndices = true;
            mesh.hasBoneWeights = true;
            mesh.skinningType = Mesh.SkinningType.RIGID;
            mesh.vertices = new VertexArrayList(vs);
            mdl.addMesh(mesh);
        }
        res.addModel(mdl);

        // (includeModels, includeTextures, preferVColOverNormal, makePolystrips, minPolystripPrims, jointsAsVisGroups, omitUnusedTextures)
        NSBMDExportSettings s = new NSBMDExportSettings(true, true, false, true, -1, false, true);
        byte[] md = new NSBMDWriter(res, s, new NNSWriterLogger.DummyLogger()).writeToMemory();
        if (ownTex) md = withTex0(md, embed ? writeTex0(texs) : null);
        int[] matAt = patchMaterials(md, mats, matWords);
        int patched = 0;
        for (int[] w : matWords) if ((w[2] & 0xF) != 0) patched++;
        Files.write(Paths.get(outDir, name + ".nsbmd"), md);
        System.out.println(outDir + "/" + name + ".nsbmd: " + md.length + " bytes, " + nv + " vertices, " + nt + " triangles, "
                           + (nj + 1) + " joints, light mask " + lights + " on " + patched + " material(s)");
        if (ownTex) System.out.println(embed ? "  its TEX0 block is written here: " + texs.size() + " texture(s)" : "  no TEX0 block (embed_textures false)");

        // ---- skeletal animations ----
        for (Object ao : arr(man.get("anims"))) {
            Map<String, Object> an = obj(ao);
            String aname = (String) an.get("name");
            name16("animation", aname);
            int frames = num(an.get("frames"));
            float[] srt = f32(base + "__" + aname + ".srt.f32");
            if (srt.length != frames * nj * 15) throw new IllegalArgumentException(aname + ": srt size does not match frames x joints x 15");
            List<Object> visible = arr(an.get("visible"));
            boolean[] shown = new boolean[frames];
            int first = -1, last = -1;
            for (int f = 0; f < frames; f++) {
                shown[f] = visible.isEmpty() || (Double) visible.get(Math.min(f, visible.size() - 1)) != 0;
                if (shown[f]) { if (first < 0) first = f; last = f; }
            }
            int shotFrames = frames, firstFrame = 0;
            if (trim && first >= 0 && (first > 0 || last < frames - 1)) {    // only the frames from the first shown to the last shown
                firstFrame = first;
                frames = last - first + 1;
                srt = java.util.Arrays.copyOfRange(srt, first * nj * 15, (last + 1) * nj * 15);
                shown = java.util.Arrays.copyOfRange(shown, first, last + 1);
            }
            SkeletalAnimation sa = new SkeletalAnimation();
            sa.name = aname;
            sa.frameCount = frames;
            sa.skeleton = skl;
            for (int j = 0; j < nj; j++) {
                SkeletalBoneTransform bt = new SkeletalBoneTransform();
                bt.name = (String) jointNames.get(j);
                for (int f = 0; f < frames; f++) {
                    int o = (f * nj + j) * 15;
                    double[] e = eulerZYX(srt, o + 3);
                    bt.sx.add(new KeyFrame(f, srt[o])); bt.sy.add(new KeyFrame(f, srt[o + 1])); bt.sz.add(new KeyFrame(f, srt[o + 2]));
                    bt.rx.add(new KeyFrame(f, (float) e[0])); bt.ry.add(new KeyFrame(f, (float) e[1])); bt.rz.add(new KeyFrame(f, (float) e[2]));
                    bt.tx.add(new KeyFrame(f, srt[o + 12])); bt.ty.add(new KeyFrame(f, srt[o + 13])); bt.tz.add(new KeyFrame(f, srt[o + 14]));
                }
                // CTRMapV's frame count is the last key's time (and it bakes one value more than that): one more
                // key, a copy of the last frame, makes the file say the manifest's frame count.
                int o = ((frames - 1) * nj + j) * 15;
                double[] e = eulerZYX(srt, o + 3);
                bt.sx.add(new KeyFrame(frames, srt[o])); bt.sy.add(new KeyFrame(frames, srt[o + 1])); bt.sz.add(new KeyFrame(frames, srt[o + 2]));
                bt.rx.add(new KeyFrame(frames, (float) e[0])); bt.ry.add(new KeyFrame(frames, (float) e[1])); bt.rz.add(new KeyFrame(frames, (float) e[2]));
                bt.tx.add(new KeyFrame(frames, srt[o + 12])); bt.ty.add(new KeyFrame(frames, srt[o + 13])); bt.tz.add(new KeyFrame(frames, srt[o + 14]));
                sa.bones.add(bt);
            }
            NSBCAExportSettings as = new NSBCAExportSettings();
            as.forceTargetAllJoints = true;
            byte[] ca = new NSBCAWriter(as, skl, sa).writeToMemory();
            int own = ca.length;
            String stepNote = "step " + step;
            if (step > 1 || ownJnt0) {
                int[] js = jointSteps(frames, nj, srt, step, shown, pos, vj);
                ca = withJnt0(ca, writeJnt0(ca, frames, nj, srt, js));
                if (stepTol >= 0) {
                    int[] cnt = new int[5];
                    for (int x : js) cnt[x]++;
                    stepNote = "joints at step 1/2/4: " + cnt[1] + "/" + cnt[2] + "/" + cnt[4] + " (largest step " + step + ", tolerance " + stepTol + ")";
                }
            }
            Files.write(Paths.get(outDir, name + "__" + aname + ".nsbca"), ca);
            System.out.println(outDir + "/" + name + "__" + aname + ".nsbca: " + ca.length + " bytes, " + frames + " frames, " + stepNote
                               + (firstFrame > 0 || frames != shotFrames ? " (TRIMMED: shot frames " + firstFrame + "-" + (firstFrame + frames - 1) + " of " + shotFrames
                                  + "; animation frame = shot frame - " + firstFrame + ")" : "")
                               + (step > 1 ? " (CTRMapV's own, step 1: " + own + " bytes)" : ""));
        }

        // ---- optional: texture translation animations ----
        for (Object ao : arr(man.get("tex_anims"))) {
            Map<String, Object> an = obj(ao);
            String aname = (String) an.get("name");
            name16("animation", aname);
            int frames = num(an.get("frames"));
            List<Object> tu = arr(an.get("tu")), tv = arr(an.get("tv"));
            MaterialAnimation ma = new MaterialAnimation();
            ma.name = aname;
            ma.frameCount = frames;
            MatAnimBoneTransform bt = new MatAnimBoneTransform();
            bt.name = (String) an.get("material");
            for (int f = 0; f <= frames; f++) {                             // one key more: see the skeletal animation
                bt.mtx[0].add(new KeyFrame(f, (float) (double) (Double) tu.get(Math.min(f, tu.size() - 1))));
                bt.mty[0].add(new KeyFrame(f, (float) (double) (Double) tv.get(Math.min(f, tv.size() - 1))));
            }
            ma.bones.add(bt);
            byte[] ta = new NSBTAWriter(new NNSWriterLogger.DummyLogger(), ma).writeToMemory();
            Files.write(Paths.get(outDir, name + "__" + aname + ".nsbta"), ta);
            System.out.println(outDir + "/" + name + "__" + aname + ".nsbta: " + ta.length + " bytes, " + frames + " frames");
        }

        // ---- optional: joint visibility animations ----
        for (Object ao : arr(man.get("vis_anims"))) {
            Map<String, Object> an = obj(ao);
            String aname = (String) an.get("name");
            name16("animation", aname);
            int frames = num(an.get("frames"));
            // CTRMapV 1.4.1's NSBVA writer cannot be used: NodeVisibilityTrack fills frameCount + 1 values into an
            // array of frameCount (ArrayIndexOutOfBounds on every animation), so the file is written here.
            boolean[][] vis = new boolean[nj + 1][];
            for (Map.Entry<String, Object> e : obj(an.get("visible")).entrySet()) {
                int node = e.getKey().equals("root") ? 0 : jointNames.indexOf(e.getKey()) + 1;
                if (node == 0 && !e.getKey().equals("root")) throw new IllegalArgumentException(aname + ": no joint " + e.getKey());
                List<Object> l = arr(e.getValue());
                vis[node] = new boolean[frames];
                for (int f = 0; f < frames; f++) vis[node][f] = (Double) l.get(Math.min(f, l.size() - 1)) != 0;
            }
            byte[] vb = writeNsbva(aname, frames, vis);
            Files.write(Paths.get(outDir, name + "__" + aname + ".nsbva"), vb);
            System.out.println(outDir + "/" + name + "__" + aname + ".nsbva: " + vb.length + " bytes, " + frames + " frames");
        }

        writeMatJson(outDir, name, md, matAt);                              // last: see the note at the textures
    }

    /** Row-major rotation matrix at m[o..o+8] -> (rx, ry, rz) with R = Rz * Ry * Rx (JOML's rotateZYX(rz, ry, rx)). */
    static double[] eulerZYX(float[] m, int o) {
        double r00 = m[o], r10 = m[o + 3], r20 = m[o + 6], r21 = m[o + 7], r22 = m[o + 8], r11 = m[o + 4], r12 = m[o + 5];
        if (Math.abs(r20) > 0.999999) {                                    // looking straight along y: rz folded into rx
            double ry = r20 < 0 ? Math.PI / 2 : -Math.PI / 2;
            return new double[] {Math.atan2(-r12, r11), ry, 0};
        }
        return new double[] {Math.atan2(r21, r22), Math.asin(-r20), Math.atan2(r10, r00)};
    }

    // ---- the materials' words -------------------------------------------------------------------------------------
    static int u16(byte[] b, int o) { return (b[o] & 255) | (b[o + 1] & 255) << 8; }
    static int u32(byte[] b, int o) { return u16(b, o) | u16(b, o + 2) << 16; }
    static void p32(byte[] b, int o, int v) { for (int k = 0; k < 4; k++) b[o + k] = (byte) (v >>> (8 * k)); }

    /** offsets of the entries of an NNS name dictionary at o (u8 dummy, u8 count, u16 size, ...): data unit offsets. */
    static int[] dict(byte[] b, int o) {
        int n = b[o + 1] & 255;
        int o2 = o + 8 + 4 + n * 4;                                         // header (8) + the patricia tree (4 + 4 a name)
        int unit = u16(b, o2);
        int[] r = new int[n];
        for (int i = 0; i < n; i++) r[i] = o2 + 4 + i * unit;
        return r;
    }

    static void p16(byte[] b, int o, int v) { b[o] = (byte) v; b[o + 1] = (byte) (v >>> 8); }

    /** [r, g, b] 0..1 -> the DS's 15-bit colour (5 bits a channel, rounded); null -> dflt. */
    static int col15(Object o, int dflt, String mat, String key) {
        if (o == null) return dflt;
        List<Object> l = arr(o);
        if (l.size() != 3) throw new IllegalArgumentException("material " + mat + " " + key + ": [r, g, b] expected");
        int c = 0;
        for (int k = 0; k < 3; k++) {
            double v = (Double) l.get(k);
            if (v < 0 || v > 1) throw new IllegalArgumentException("material " + mat + " " + key + ": channels are 0..1");
            c |= (int) Math.round(v * 31) << (5 * k);
        }
        return c;
    }

    /** A manifest material's words (see the header comment): {diffAmb, specEmi, polyAttr, repeat, lit}. */
    static int[] matWords(Map<String, Object> m, int lights, List<Object> texMaps) {
        String name = (String) m.get("name"), mode = m.get("mode") == null ? "opaque" : (String) m.get("mode"), cull = (String) m.get("cull");
        String wrap = m.get("wrap") == null ? "repeat" : (String) m.get("wrap");
        boolean lit = Boolean.TRUE.equals(m.get("lit"));
        Map<String, Object> t = null;
        for (Object to : texMaps) if (obj(to).get("name").equals(m.get("texture"))) t = obj(to);
        if (t == null) throw new IllegalArgumentException("material " + name + ": texture " + m.get("texture") + " is not in the manifest's textures");
        if (!wrap.equals("repeat") && !wrap.equals("clamp")) throw new IllegalArgumentException("material " + name + ": wrap " + wrap);
        if (cull != null && !cull.equals("back") && !cull.equals("front") && !cull.equals("none")) throw new IllegalArgumentException("material " + name + ": cull " + cull);
        int alpha = 31;
        if (mode.equals("blend")) {
            if (m.get("alpha") == null) throw new IllegalArgumentException("material " + name + ": mode blend needs \"alpha\" (1..30)");
            alpha = num(m.get("alpha"));
            if (alpha < 1 || alpha > 30) throw new IllegalArgumentException("material " + name + ": alpha " + alpha + " (1..30)");
        } else if (mode.equals("clip")) {
            if (!Boolean.TRUE.equals(t.get("transparent0")))
                throw new IllegalArgumentException("material " + name + ": mode clip needs a transparent0 texture (" + t.get("name") + " is not)");
        } else if (!mode.equals("opaque")) throw new IllegalArgumentException("material " + name + ": mode " + mode);
        if (m.get("alpha") != null && !mode.equals("blend")) throw new IllegalArgumentException("material " + name + ": \"alpha\" is for mode blend");
        int mask = lights;
        if (m.get("lights") != null) {
            mask = num(m.get("lights"));
            if (mask < 0 || mask > 15) throw new IllegalArgumentException("material " + name + ": lights " + mask + " (0..15)");
        }
        int pid = m.get("polygon_id") == null ? 0 : num(m.get("polygon_id"));
        if (pid < 0 || pid > 63) throw new IllegalArgumentException("material " + name + ": polygon_id " + pid + " (0..63)");
        if (m.get("colour") != null && lit) throw new IllegalArgumentException("material " + name + ": \"colour\" is for lit false (a lit material's diffuse is white)");
        // back-face culling = only the front drawn (bit 7); front-face culling = only the back (bit 6)
        int faces = "back".equals(cull) ? 0x80 : "front".equals(cull) ? 0x40 : 0xC0;
        return new int[] {lit ? 0x7FFF : col15(m.get("colour"), 0x7FFF, name, "colour") | 0x8000,
                          col15(m.get("emission"), 0, name, "emission") << 16,
                          (lit ? mask : 0) | faces | alpha << 16 | pid << 24, wrap.equals("repeat") ? 1 : 0, lit ? 1 : 0};
    }

    /** The MDL0 material records of an NSBMD (first model): their names into names (if not null) -> their offsets. */
    static int[] materialRecords(byte[] b, String[] names) {
        int nblk = u16(b, 0xE);
        for (int k = 0; k < nblk; k++) {
            int blk = u32(b, 0x10 + 4 * k);
            if (b[blk] != 'M' || b[blk + 1] != 'D' || b[blk + 2] != 'L' || b[blk + 3] != '0') continue;
            int mdl = blk + u32(b, dict(b, blk + 8)[0]);
            int mats = mdl + u32(b, mdl + 8);                               // NNSG3dResMdl.ofsMat
            int d = mats + 4, n = b[d + 1] & 255, nameAt = d + 8 + 4 + n * 4 + 4 + n * 4;
            int[] es = dict(b, d), out = new int[n];
            for (int i = 0; i < n; i++) {
                int e = nameAt + 16 * i, len = 0;
                while (len < 16 && b[e + len] != 0) len++;
                if (names != null) names[i] = new String(b, e, len, StandardCharsets.US_ASCII);
                out[i] = mats + u32(b, es[i]);
            }
            return out;
        }
        throw new IllegalStateException("no MDL0 block");
    }

    /** NNSG3dResMatData: +4 diffAmb, +8 specEmi, +12 polyAttr, +16 polyAttrMask, +20 texImageParam, +30 u16 flag.
     *  Writes each material's words from the manifest (CTRMapV: one light, no translucency, no polygon id).
     *  -> the record offsets, in the file's order. */
    static int[] patchMaterials(byte[] b, List<Object> mats, int[][] words) {
        String[] names = new String[256];
        int[] recs = materialRecords(b, names);
        if (recs.length != mats.size()) throw new IllegalStateException(recs.length + " materials in the file, " + mats.size() + " in the manifest");
        for (int i = 0; i < recs.length; i++) {
            int[] w = null;
            for (int k = 0; k < mats.size(); k++) if (names[i].equals(obj(mats.get(k)).get("name"))) w = words[k];
            if (w == null) throw new IllegalStateException("CTRMapV wrote a material the manifest does not have: " + names[i]);
            int mat = recs[i];
            p32(b, mat + 4, w[0]);
            p32(b, mat + 8, w[1]);
            p32(b, mat + 12, w[2]);
            // the mask says which polygon attribute bits are the material's: lights, mode, faces, alpha, id must be
            if ((u32(b, mat + 16) & 0x3F1F00FF) != 0x3F1F00FF) throw new IllegalStateException("polygon attribute mask " + Integer.toHexString(u32(b, mat + 16)));
            p32(b, mat + 20, (u32(b, mat + 20) & ~0x30000) | (w[3] != 0 ? 0x30000 : 0));
            p16(b, mat + 30, u16(b, mat + 30) | 0x7C0);                    // DIFFUSE, AMBIENT, VTXCOLOR, SPECULAR, EMISSION: the material's own
        }
        return recs;
    }

    /** NAME.mat.json, from the file as it is on disk (read back and compared with the bytes just patched). */
    static void writeMatJson(String outDir, String name, byte[] md, int[] matAt) throws Exception {
        byte[] f = Files.readAllBytes(Paths.get(outDir, name + ".nsbmd"));
        if (!java.util.Arrays.equals(f, md)) throw new IllegalStateException(name + ".nsbmd on disk is not what was written");
        String[] names = new String[256];
        int[] recs = materialRecords(f, names);
        StringBuilder sb = new StringBuilder("{\"model\": \"" + name + "\", \"file\": \"" + name + ".nsbmd\", \"materials\": [");
        for (int i = 0; i < recs.length; i++) {
            int mat = recs[i];
            if (matAt[i] != mat) throw new IllegalStateException("material record moved: " + names[i]);
            sb.append(i == 0 ? "\n" : ",\n").append("  {\"name\": \"").append(names[i]).append("\", \"index\": ").append(i).append(", \"offset\": ").append(mat);
            String[] keys = {"diffAmb", "specEmi", "polyAttr", "polyAttrMask", "texImageParam", "flag"};
            int[] offs = {4, 8, 12, 16, 20, 30};
            for (int k = 0; k < keys.length; k++) {
                int size = keys[k].equals("flag") ? 2 : 4;
                long v = size == 2 ? u16(f, mat + offs[k]) : u32(f, mat + offs[k]) & 0xFFFFFFFFL;
                sb.append(",\n   \"").append(keys[k]).append("\": {\"offset\": ").append(mat + offs[k]).append(", \"size\": ").append(size).append(", \"value\": ").append(v).append("}");
            }
            sb.append("}");
        }
        sb.append("\n]}\n");
        Files.write(Paths.get(outDir, name + ".mat.json"), sb.toString().getBytes(StandardCharsets.US_ASCII));
    }

    // ---- textures written here: the TEX0 block ---------------------------------------------------------------------
    static final String[] FORMATS = {null, "a3i5", "palette4", "palette16", "palette256", null, "a5i3"};   // the DS's format numbers

    /** CTRMapV's converter is kept for what it did before (16 / 256 colours, nothing transparent). */
    static boolean texNeedsOwn(Map<String, Object> t) {
        Object f = t.get("format");
        return Boolean.TRUE.equals(t.get("transparent0")) || !(f == null || f.equals("palette16") || f.equals("palette256"));
    }

    static List<Tex> texList(Map<String, Object> man) {
        List<Tex> texs = new ArrayList<>();
        for (Object to : arr(man.get("textures"))) {
            Tex t = new Tex(obj(to));
            for (Tex o : texs) if (o.name.equals(t.name)) throw new IllegalArgumentException("two textures named " + t.name);
            texs.add(t);
        }
        return texs;
    }

    static class Tex {
        final String name, png, format;
        final boolean t0;
        int w, h, fmt;
        byte[] data;                                                        // the image as the DS stores it
        short[] pal;                                                        // the whole palette (4 / 16 / 256 / 32 / 8 colours)
        Tex(Map<String, Object> t) {
            name = (String) t.get("name"); png = (String) t.get("png"); format = (String) t.get("format");
            t0 = Boolean.TRUE.equals(t.get("transparent0"));
            name16("texture", name);
            name16("palette", name + "_pl");
        }

        void encode() throws Exception {
            if (format == null) throw new IllegalArgumentException("texture " + name + ": \"format\" is needed here");
            fmt = java.util.Arrays.asList(FORMATS).indexOf(format);
            if (fmt < 1) throw new IllegalArgumentException("texture " + name + ": format " + format + " (palette4, palette16, palette256, a3i5, a5i3)");
            BufferedImage img = javax.imageio.ImageIO.read(new File(png));
            if (img == null) throw new IllegalArgumentException("cannot read " + png);
            w = img.getWidth(); h = img.getHeight();
            if (w < 8 || h < 8 || w > 1024 || h > 1024 || (w & (w - 1)) != 0 || (h & (h - 1)) != 0)
                throw new IllegalArgumentException("texture " + name + ": " + w + "x" + h + " (the DS takes powers of two, 8..1024)");
            boolean alphaFmt = fmt == 1 || fmt == 6;
            int colours = fmt == 1 ? 32 : fmt == 2 ? 4 : fmt == 3 ? 16 : fmt == 4 ? 256 : 8, levels = fmt == 1 ? 8 : 32;
            if (alphaFmt && t0) throw new IllegalArgumentException("texture " + name + ": transparent0 is for the palette formats (" + format + " has its own alpha)");
            int bpp = fmt == 2 ? 2 : fmt == 3 ? 4 : 8;
            data = new byte[w * h * bpp / 8];
            pal = new short[colours];
            Map<Integer, Integer> index = new LinkedHashMap<>();
            int first = t0 ? 1 : 0, clear = 0;
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++) {
                    int argb = img.getRGB(x, y), a = argb >>> 24;
                    int c = (argb >> 19 & 31) | (argb >> 11 & 31) << 5 | (argb >> 3 & 31) << 10;
                    int level = alphaFmt ? (a * (levels - 1) * 2 + 255) / 510 : a >= 128 ? 1 : 0, v;
                    if (level == 0) {
                        if (!alphaFmt && !t0) clear++;
                        v = 0;
                    } else {
                        Integer at = index.get(c);
                        if (at == null) { at = first + index.size(); index.put(c, at); }
                        v = alphaFmt ? (fmt == 1 ? level << 5 | at : level << 3 | at) : at;
                    }
                    if (level != 0 && index.size() > colours - first) continue;   // counted below; the image is not used
                    int p = y * w + x;
                    if (bpp == 8) data[p] = (byte) v;
                    else if (bpp == 4) data[p >> 1] |= (byte) (v << (4 * (p & 1)));
                    else data[p >> 2] |= (byte) (v << (2 * (p & 3)));
                }
            if (clear > 0) throw new IllegalArgumentException("texture " + name + " (" + png + "): " + clear + " pixels under alpha 128, and " + format
                                                              + " without transparent0 has no transparent colour (use \"transparent0\": true, a3i5 or a5i3)");
            if (index.size() > colours - first)
                throw new IllegalArgumentException("texture " + name + " (" + png + "): " + index.size() + " colours (5 bits a channel"
                    + (alphaFmt ? ", pixels above alpha level 0" : t0 ? ", pixels from alpha 128" : "") + "), " + format + (t0 ? " with transparent0" : "")
                    + " holds " + (colours - first) + ": nothing is reduced or dithered here, give it fewer colours or another format");
            for (Map.Entry<Integer, Integer> e : index.entrySet()) pal[e.getValue()] = (short) (int) e.getKey();
        }
    }

    /** An NNS name dictionary: header, patricia tree (CTRMapV's builder), unit size, the data units, the names. */
    static byte[] nnsDict(List<String> names, List<byte[]> units) throws Exception {
        int n = names.size(), unit = units.get(0).length;
        if (n > 255) throw new IllegalArgumentException("over 255 names in a dictionary");
        List<PatriciaTreeNode> nodes = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            PatriciaTreeNode p = new PatriciaTreeNode();
            p.name = names.get(i);
            p.dataEntryNo = i;
            nodes.add(p);
        }
        List<PatriciaTreeNode> tree = NNSPatriciaTreeWriter.createPATRICIATreeList(nodes);
        if (tree.size() != n + 1) throw new IllegalStateException("patricia tree size");
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        int size = 8 + (n + 1) * 4 + 4 + n * unit + n * 16;
        o.write(0); o.write(n); w16(o, size); w16(o, 8); w16(o, 8 + (n + 1) * 4);
        DataOutputStream dos = new DataOutputStream(o);
        for (PatriciaTreeNode p : tree) p.writeNode(dos);
        dos.flush();
        if (o.size() != 8 + (n + 1) * 4) throw new IllegalStateException("patricia tree node size");
        w16(o, unit); w16(o, 4 + n * unit);
        for (byte[] u : units) o.write(u);
        for (String s : names) {
            byte[] nm = s.getBytes(StandardCharsets.US_ASCII);
            o.write(nm, 0, nm.length);
            for (int k = nm.length; k < 16; k++) o.write(0);
        }
        return o.toByteArray();
    }

    static byte[] le32(int a, int b) { byte[] r = new byte[8]; p32(r, 0, a); p32(r, 4, b); return r; }

    /** A TEX0 block (NNSG3dResTex; the layout CTRMapV writes and Black 2's files have, read back by
     *  g3d_roundtrip.py): header 0x3C, the texture dictionary (a unit: the TEXIMAGE_PARAM word with the image's
     *  offset / 8 in its low 16 bits, then 0x80000000 | height << 11 | width), the palette dictionary (a unit: u16
     *  offset / 8, u16 1 for a 4-colour palette), the images, the palettes. No 4x4-compressed textures.
     *  NNS makes a palette's base from its offset: in 8-byte units for a 4-colour palette, in 16-byte units for the
     *  others, so those are at multiples of 16 (first), the 4-colour ones after them at multiples of 8. */
    static byte[] writeTex0(List<Tex> texs) throws Exception {
        if (texs.isEmpty()) throw new IllegalArgumentException("no textures in the manifest");
        int n = texs.size();
        int[] texAt = new int[n], palAt = new int[n];
        int texBytes = 0, palBytes = 0;
        boolean pal4 = false;
        for (int i = 0; i < n; i++) { texAt[i] = texBytes; texBytes += (texs.get(i).data.length + 7) & ~7; }
        for (int i = 0; i < n; i++) if (texs.get(i).fmt != 2) { palAt[i] = palBytes; palBytes += (texs.get(i).pal.length * 2 + 15) & ~15; }
        for (int i = 0; i < n; i++) if (texs.get(i).fmt == 2) { palAt[i] = palBytes; palBytes += 8; pal4 = true; }
        palBytes = (palBytes + 7) & ~7;
        if (texBytes > 0xFFFF * 8 || palBytes > 0xFFFF * 8) throw new IllegalArgumentException("texture data over the format's size fields");
        List<String> tn = new ArrayList<>(), pn = new ArrayList<>();
        List<byte[]> tu = new ArrayList<>(), pu = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            Tex t = texs.get(i);
            int param = texAt[i] >> 3 | (Integer.numberOfTrailingZeros(t.w) - 3) << 20 | (Integer.numberOfTrailingZeros(t.h) - 3) << 23
                      | t.fmt << 26 | (t.t0 ? 1 << 29 : 0);
            tn.add(t.name); tu.add(le32(param, 0x80000000 | t.h << 11 | t.w));
            byte[] u = new byte[4];
            p16(u, 0, palAt[i] >> 3); p16(u, 2, t.fmt == 2 ? 1 : 0);
            pn.add(t.name + "_pl"); pu.add(u);
        }
        byte[] td = nnsDict(tn, tu), pd = nnsDict(pn, pu);
        int ofsTex = (0x3C + td.length + pd.length + 15) & ~15, ofsPal = ofsTex + texBytes, size = ofsPal + palBytes;
        byte[] b = new byte[size];
        b[0] = 'T'; b[1] = 'E'; b[2] = 'X'; b[3] = '0';
        p32(b, 4, size);
        p16(b, 0x0C, texBytes >> 3); p16(b, 0x0E, 0x3C); p32(b, 0x14, ofsTex);
        p16(b, 0x1E, 0x3C); p32(b, 0x24, ofsPal); p32(b, 0x28, ofsPal);   // no 4x4-compressed data
        p16(b, 0x30, palBytes >> 3); p16(b, 0x32, pal4 ? 0x8000 : 0); p16(b, 0x34, 0x3C + td.length); p32(b, 0x38, ofsPal);
        System.arraycopy(td, 0, b, 0x3C, td.length);
        System.arraycopy(pd, 0, b, 0x3C + td.length, pd.length);
        for (int i = 0; i < n; i++) {
            Tex t = texs.get(i);
            System.arraycopy(t.data, 0, b, ofsTex + texAt[i], t.data.length);
            for (int k = 0; k < t.pal.length; k++) p16(b, ofsPal + palAt[i] + 2 * k, t.pal[k]);
        }
        return b;
    }

    /** CTRMapV's NSBMD (MDL0, then TEX0) with its TEX0 block replaced, or dropped (tex0 == null: one block). */
    static byte[] withTex0(byte[] file, byte[] tex0) {
        if (u16(file, 0xE) != 2 || file[u32(file, 0x10)] != 'M' || file[u32(file, 0x14)] != 'T') throw new IllegalStateException("CTRMapV's NSBMD is not MDL0 + TEX0");
        int mdlAt = u32(file, 0x10), texAt = u32(file, 0x14), mdlLen = u32(file, mdlAt + 4);
        if (mdlAt + mdlLen > texAt || texAt - mdlAt - mdlLen > 15) throw new IllegalStateException("CTRMapV's MDL0 does not end at its TEX0");
        int head = tex0 == null ? 0x14 : 0x18, keep = tex0 == null ? (mdlLen + 3) & ~3 : texAt - mdlAt;   // with CTRMapV's padding before TEX0
        byte[] out = new byte[head + keep + (tex0 == null ? 0 : tex0.length)];
        System.arraycopy(file, 0, out, 0, 0x10);
        p16(out, 0xE, tex0 == null ? 1 : 2);
        p32(out, 0x10, head);
        System.arraycopy(file, mdlAt, out, head, Math.min(keep, texAt - mdlAt));   // a block's offsets are its own: it can move
        if (tex0 != null) {
            p32(out, 0x14, head + keep);
            System.arraycopy(tex0, 0, out, head + keep, tex0.length);
        }
        p32(out, 8, out.length);
        return out;
    }

    /** --textures: NAME.nsbtx, a BTX0 file with the manifest's textures (CTRMapV's file header, this file's TEX0). */
    static void textures(String jsonPath, String outDir) throws Exception {
        Map<String, Object> man = obj(new Json(new String(Files.readAllBytes(Paths.get(jsonPath)), StandardCharsets.UTF_8)).value());
        String name = (String) man.get("name");
        new File(outDir).mkdirs();
        List<Tex> texs = texList(man);
        List<Texture> standIn = new ArrayList<>();
        for (Tex t : texs) {
            t.encode();
            Texture tex = TextureConverter.texFromBufferedImage(t.name, new BufferedImage(t.w, t.h, BufferedImage.TYPE_INT_RGB), false);
            tex.name = t.name;
            if (standIn.isEmpty()) standIn.add(tex);                        // one is enough for the header
        }
        byte[] tex0 = writeTex0(texs);
        byte[] head = new NSBTXWriter(standIn, new NNSWriterLogger.DummyLogger()).writeToMemory();
        if (head[0] != 'B' || head[1] != 'T' || head[2] != 'X' || head[3] != '0' || u16(head, 0xE) != 1 || u32(head, 0x10) != 0x14)
            throw new IllegalStateException("CTRMapV's NSBTX header is not the expected one");
        byte[] out = new byte[0x14 + tex0.length];
        System.arraycopy(head, 0, out, 0, 0x14);
        System.arraycopy(tex0, 0, out, 0x14, tex0.length);
        p32(out, 8, out.length);
        Files.write(Paths.get(outDir, name + ".nsbtx"), out);
        System.out.println(outDir + "/" + name + ".nsbtx: " + out.length + " bytes, " + texs.size() + " textures (" + u16(tex0, 0x0C) * 8 + " B images, "
                           + u16(tex0, 0x30) * 8 + " B palettes)");
        for (Tex t : texs) System.out.println("  " + t.name + ": " + t.w + "x" + t.h + " " + t.format + (t.t0 ? ", colour 0 transparent" : ""));
    }

    // ---- --step 2 / 4: the JNT0 block written here ------------------------------------------------------------------
    static int fx32(double v) { return (int) Math.round(v * 4096.0); }

    /** CTRMapV's file with its JNT0 block replaced (one block a file: header 16 bytes, one offset, the block). */
    static byte[] withJnt0(byte[] file, byte[] jnt0) {
        int blk = u32(file, 0x10);
        byte[] out = new byte[blk + jnt0.length];
        System.arraycopy(file, 0, out, 0, blk);
        System.arraycopy(jnt0, 0, out, blk, jnt0.length);
        p32(out, 8, out.length);
        return out;
    }

    /** NNS's packed 3x3 (5 x s16), as CTRMapV writes it and Black 2's own files read (g3d_roundtrip.py --selfcheck):
     *  d[0..4] = _00, _01, _02, _10, _11 at 1.12 in the top 13 bits; _12's bits 0-2, 3-5, 6-8, 9-11 in the low 3 bits
     *  of d[3], d[2], d[1], d[0] and its sign in d[4]'s; the third row is the cross product at run time.
     *  NNS's _rc is a row-vector matrix: the transpose of the exporter's (row-major, column-vector) one at m[o]. */
    static short[] rot5(float[] m, int o) {
        int m00 = q13(m[o]), m01 = q13(m[o + 3]), m02 = q13(m[o + 6]);
        int m10 = q13(m[o + 1]), m11 = q13(m[o + 4]), m12 = q13(m[o + 7]);
        short[] d = new short[5];
        d[0] = (short) ((m00 << 3) | ((m12 >> 9) & 7));
        d[1] = (short) ((m01 << 3) | ((m12 >> 6) & 7));
        d[2] = (short) ((m02 << 3) | ((m12 >> 3) & 7));
        d[3] = (short) ((m10 << 3) | (m12 & 7));
        d[4] = (short) ((m11 << 3) | ((m12 >> 15) & 7));
        return d;
    }

    static int q13(double v) {
        int q = (int) Math.round(v * 4096.0);
        return Math.max(-4095, Math.min(4095, q));
    }

    /** The stored frame indices of a stepped track: every step-th frame up to the last multiple of step, then every
     *  frame after it (NNS reads frame f > lastInterp as stored[(lastInterp >> shift) + (f & (step - 1))]). */
    static List<Integer> storedFrames(int frames, int step) {
        int shift = step == 1 ? 0 : step == 2 ? 1 : 2;
        int lastInterp = ((frames - 1) >> shift) << shift;                  // the last frame with a stored value on the grid
        List<Integer> stored = new ArrayList<>();
        for (int f = 0; f <= lastInterp; f += step) stored.add(f);
        for (int f = lastInterp + 1; f < frames; f++) stored.add(f);
        return stored;
    }

    /** The frame step of each joint: --step for all, or with --step-tol the largest of 4 / 2 / 1 (not over --step)
     *  whose interpolated frames keep the joint's vertices within the tolerance (scene units) of the true pose on
     *  every SHOWN frame. The test moves the eight corners of the joint's vertices' box (the error of an affine map
     *  is largest at a corner) with NNS's interpolation: translation and scale blended linearly, the two rotation
     *  matrices blended, their first two NNS rows renormalised and the third their cross product. */
    static int[] jointSteps(int frames, int nj, float[] srt, int maxStep, boolean[] shown, float[] pos, int[] vj) {
        int[] out = new int[nj];
        java.util.Arrays.fill(out, maxStep);
        if (stepTol < 0 || maxStep == 1) return out;
        double[][] lo = new double[nj][3], hi = new double[nj][3];
        for (int j = 0; j < nj; j++) { java.util.Arrays.fill(lo[j], 1e30); java.util.Arrays.fill(hi[j], -1e30); }
        for (int v = 0; v < vj.length; v++)
            for (int c = 0; c < 3; c++) { lo[vj[v]][c] = Math.min(lo[vj[v]][c], pos[v * 3 + c]); hi[vj[v]][c] = Math.max(hi[vj[v]][c], pos[v * 3 + c]); }
        for (int j = 0; j < nj; j++) {
            if (lo[j][0] > hi[j][0]) continue;                               // no vertices: anything goes
            for (int step = maxStep; step > 1; step >>= 1) {
                int shift = step == 2 ? 1 : 2, lastInterp = ((frames - 1) >> shift) << shift;
                double worst = 0;
                for (int f = 0; f < lastInterp && worst <= stepTol; f++) {
                    if ((f & (step - 1)) == 0 || !shown[f]) continue;
                    int a = ((f >> shift) << shift) * nj + j, b = a + step * nj;
                    double w = (f & (step - 1)) / (double) step;
                    double[] m = new double[15];
                    for (int k = 0; k < 15; k++) m[k] = srt[a * 15 + k] * (1 - w) + srt[b * 15 + k] * w;
                    // NNS rows 0 and 1 = this matrix's columns 0 and 1 (entries 3 + 3r + c)
                    double n0 = Math.sqrt(m[3] * m[3] + m[6] * m[6] + m[9] * m[9]), n1 = Math.sqrt(m[4] * m[4] + m[7] * m[7] + m[10] * m[10]);
                    double[] c0 = {m[3] / n0, m[6] / n0, m[9] / n0}, c1 = {m[4] / n1, m[7] / n1, m[10] / n1};
                    double[] c2 = {c0[1] * c1[2] - c0[2] * c1[1], c0[2] * c1[0] - c0[0] * c1[2], c0[0] * c1[1] - c0[1] * c1[0]};
                    int t = (f * nj + j) * 15;
                    for (int corner = 0; corner < 8; corner++) {
                        double[] p = {(corner & 1) == 0 ? lo[j][0] : hi[j][0], (corner & 2) == 0 ? lo[j][1] : hi[j][1], (corner & 4) == 0 ? lo[j][2] : hi[j][2]};
                        double e = 0;
                        for (int r = 0; r < 3; r++) {
                            double got = c0[r] * m[0] * p[0] + c1[r] * m[1] * p[1] + c2[r] * m[2] * p[2] + m[12 + r];
                            double want = srt[t + 3 + 3 * r] * srt[t] * p[0] + srt[t + 4 + 3 * r] * srt[t + 1] * p[1] + srt[t + 5 + 3 * r] * srt[t + 2] * p[2] + srt[t + 12 + r];
                            e += (got - want) * (got - want);
                        }
                        worst = Math.max(worst, Math.sqrt(e));
                    }
                }
                out[j] = step;
                if (worst <= stepTol) break;
                out[j] = step >> 1;
            }
        }
        return out;
    }

    /** The JNT0 block with this file's own animation data. steps[j]: the frame step of joint j's tracks (1, 2, 4). */
    static byte[] writeJnt0(byte[] ctrmap, int frames, int nj, float[] srt, int[] steps) throws Exception {
        int nodes = nj + 1;

        // the rotation pool (rot5), shared by all joints; identical matrices stored once
        Map<String, Integer> rotIdx = new LinkedHashMap<>();
        ByteArrayOutputStream rotPool = new ByteArrayOutputStream();
        ByteArrayOutputStream data = new ByteArrayOutputStream();           // track data, after the node records
        int[] tag = new int[nodes];
        int[][] rec = new int[nodes][];                                     // node record words; offsets patched below
        boolean[][] isOff = new boolean[nodes][];
        tag[0] = 0x4 | 0x80 | 0x400;                                        // root: the model's rest pose (as CTRMapV writes it)
        rec[0] = new int[0]; isOff[0] = new boolean[0];
        for (int j = 0; j < nj; j++) {
            int node = j + 1, flags = node << 24;
            int step = steps[j], shift = step == 1 ? 0 : step == 2 ? 1 : 2;
            List<Integer> stored = storedFrames(frames, step);
            int info = shift << 30 | (step == 1 ? frames : ((frames - 1) >> shift) << shift) << 16;   // bits 16-28: the last frame that interpolates
            List<Integer> w = new ArrayList<>();
            List<Boolean> off = new ArrayList<>();
            // translation: x, y, z
            for (int c = 0; c < 3; c++) {
                boolean constant = true;
                for (int f = 1; f < frames && constant; f++) constant = fx32(srt[(f * nj + j) * 15 + 12 + c]) == fx32(srt[j * 15 + 12 + c]);
                if (constant) {
                    flags |= 0x8 << c;
                    w.add(fx32(srt[j * 15 + 12 + c])); off.add(false);
                } else {
                    boolean small = true;                                   // every value fits fx16: 2 bytes a value
                    for (int f : stored) { int v = fx32(srt[(f * nj + j) * 15 + 12 + c]); if (v < -32768 || v > 32767) small = false; }
                    w.add(info | (small ? 0x20000000 : 0)); off.add(false);
                    w.add(data.size()); off.add(true);
                    for (int f : stored) {
                        int v = fx32(srt[(f * nj + j) * 15 + 12 + c]);
                        if (small) w16(data, v); else w32(data, v);
                    }
                    if ((data.size() & 2) != 0) w16(data, 0);
                }
            }
            // rotation
            {
                int[] idx = new int[stored.size()];
                boolean constant = true;
                for (int k = 0; k < idx.length; k++) {
                    short[] d = rot5(srt, (stored.get(k) * nj + j) * 15 + 3);
                    String key = d[0] + "," + d[1] + "," + d[2] + "," + d[3] + "," + d[4];
                    Integer at = rotIdx.get(key);
                    if (at == null) {
                        at = rotIdx.size();
                        rotIdx.put(key, at);
                        for (short x : d) w16(rotPool, x);
                    }
                    idx[k] = at;
                    if (idx[k] != idx[0]) constant = false;
                }
                if (constant) for (int f = 0; f < frames && constant; f++) {    // constant on the stored frames only is not constant
                    short[] d = rot5(srt, (f * nj + j) * 15 + 3), d0 = rot5(srt, j * 15 + 3);
                    for (int k = 0; k < 5; k++) if (d[k] != d0[k]) constant = false;
                }
                if (rotIdx.size() > 0x7FFF) throw new IllegalStateException("over 32767 different rotations");
                if (constant) {
                    flags |= 0x100;
                    w.add(idx[0]); off.add(false);
                } else {
                    w.add(info); off.add(false);
                    w.add(data.size()); off.add(true);
                    for (int x : idx) w16(data, x);
                    if ((data.size() & 2) != 0) w16(data, 0);
                }
            }
            // scale: x, y, z (value and its inverse)
            for (int c = 0; c < 3; c++) {
                boolean constant = true;
                for (int f = 1; f < frames && constant; f++) constant = fx32(srt[(f * nj + j) * 15 + c]) == fx32(srt[j * 15 + c]);
                if (constant) {
                    flags |= 0x800 << c;
                    w.add(fx32(srt[j * 15 + c])); off.add(false);
                    w.add(fx32(1.0 / srt[j * 15 + c])); off.add(false);
                } else {
                    w.add(info); off.add(false);
                    w.add(data.size()); off.add(true);
                    for (int f : stored) { double v = srt[(f * nj + j) * 15 + c]; w32(data, fx32(v)); w32(data, fx32(1.0 / v)); }
                }
            }
            tag[node] = flags;
            rec[node] = new int[w.size()];
            isOff[node] = new boolean[w.size()];
            for (int k = 0; k < w.size(); k++) { rec[node][k] = w.get(k); isOff[node][k] = off.get(k); }
        }

        // layout, offsets from the animation's start ("J\0AC"): header 20 + u16 offsets a node (padded), node records,
        // track data, the rot3 pool (empty here), the rot5 pool
        int head = 4 + 2 + 2 + 4 + 4 + 4 + nodes * 2;
        head = (head + 3) & ~3;
        int recBytes = 0;
        for (int n = 0; n < nodes; n++) recBytes += 4 + rec[n].length * 4;
        int dataAt = head + recBytes, rot3At = dataAt + data.size(), rot5At = rot3At;
        ByteArrayOutputStream an = new ByteArrayOutputStream();
        an.write(new byte[] {'J', 0, 'A', 'C'});
        w16(an, frames); w16(an, nodes); w32(an, 0);                        // annFlag 0, as CTRMapV and Black 2's files
        w32(an, rot3At); w32(an, rot5At);
        int at = head;
        for (int n = 0; n < nodes; n++) { w16(an, at); at += 4 + rec[n].length * 4; }
        while (an.size() < head) an.write(0);
        for (int n = 0; n < nodes; n++) {
            w32(an, tag[n]);
            for (int k = 0; k < rec[n].length; k++) w32(an, isOff[n][k] ? rec[n][k] + dataAt : rec[n][k]);
        }
        an.write(data.toByteArray());
        an.write(rotPool.toByteArray());
        while ((an.size() & 3) != 0) an.write(0);

        // the block: "JNT0", size and the one-entry name dictionary are CTRMapV's (same name, same bytes); the
        // animation follows the dictionary
        int blkAt = u32(ctrmap, 0x10);
        int anmAt = blkAt + u32(ctrmap, dict(ctrmap, blkAt + 8)[0]);
        if (ctrmap[anmAt] != 'J' || ctrmap[anmAt + 2] != 'A') throw new IllegalStateException("CTRMapV's JNT0 layout is not the expected one");
        byte[] out = new byte[anmAt - blkAt + an.size()];
        System.arraycopy(ctrmap, blkAt, out, 0, anmAt - blkAt);
        System.arraycopy(an.toByteArray(), 0, out, anmAt - blkAt, an.size());
        p32(out, 4, out.length);
        return out;
    }

    /** A whole NSBVA (layout checked against Black 2's 39 own files by g3d_roundtrip.py --selfcheck): header, one
     *  VIS0 block with a one-name dictionary, then "V\0AV", frames, nodes, size, 0 and one bit a frame and node
     *  (bit frame * nodes + node, lowest bit first; 1 = shown). vis[node] == null: always shown. */
    static byte[] writeNsbva(String aname, int frames, boolean[][] vis) {
        int nodes = vis.length, words = (frames * nodes + 31) / 32, anm = 12 + words * 4;
        int[] bits = new int[words];
        for (int f = 0; f < frames; f++)
            for (int n = 0; n < nodes; n++)
                if (vis[n] == null || vis[n][f]) bits[(f * nodes + n) >> 5] |= 1 << ((f * nodes + n) & 31);
        byte[] nm = aname.getBytes(StandardCharsets.US_ASCII);
        int top = 0;                                                        // the name's highest set bit (its patricia node)
        for (int k = 0; k < nm.length; k++) for (int b = 0; b < 8; b++) if ((nm[k] >> b & 1) != 0) top = k * 8 + b;
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        o.write(new byte[] {'B', 'V', 'A', '0', (byte) 0xFF, (byte) 0xFE, 1, 0}, 0, 8);
        w32(o, 0x14 + 8 + 0x28 + anm); w16(o, 0x10); w16(o, 1); w32(o, 0x14);
        o.write(new byte[] {'V', 'I', 'S', '0'}, 0, 4);
        w32(o, 8 + 0x28 + anm);
        o.write(0); o.write(1); w16(o, 0x28); w16(o, 8); w16(o, 0x10);      // dictionary: 1 entry, 40 bytes
        o.write(0x7F); o.write(1); o.write(0); o.write(0);                  // patricia root
        o.write(top); o.write(0); o.write(1); o.write(0);                   // the one name's node
        w16(o, 4); w16(o, 8); w32(o, 8 + 0x28);                             // unit size, names offset, the animation's offset
        o.write(nm, 0, nm.length);
        for (int k = nm.length; k < 16; k++) o.write(0);
        o.write(new byte[] {'V', 0, 'A', 'V'}, 0, 4);
        w16(o, frames); w16(o, nodes); w16(o, anm); w16(o, 0);
        for (int x : bits) w32(o, x);
        return o.toByteArray();
    }

    static void w16(ByteArrayOutputStream o, int v) { o.write(v); o.write(v >>> 8); }
    static void w32(ByteArrayOutputStream o, int v) { w16(o, v); w16(o, v >>> 16); }

    // ---- a small JSON reader (objects -> LinkedHashMap, arrays -> ArrayList, numbers -> Double) ---------------------
    static class Json {
        final String s; int i = 0;
        Json(String s) { this.s = s; }
        void ws() { while (i < s.length() && Character.isWhitespace(s.charAt(i))) i++; }
        Object value() {
            ws();
            char c = s.charAt(i);
            if (c == '{') {
                Map<String, Object> m = new LinkedHashMap<>();
                i++; ws();
                if (s.charAt(i) == '}') { i++; return m; }
                while (true) {
                    ws(); String k = string(); ws(); i++;                    // ':'
                    m.put(k, value()); ws();
                    if (s.charAt(i++) == '}') return m;
                }
            }
            if (c == '[') {
                List<Object> l = new ArrayList<>();
                i++; ws();
                if (s.charAt(i) == ']') { i++; return l; }
                while (true) {
                    l.add(value()); ws();
                    if (s.charAt(i++) == ']') return l;
                }
            }
            if (c == '"') return string();
            if (s.startsWith("true", i)) { i += 4; return Boolean.TRUE; }
            if (s.startsWith("false", i)) { i += 5; return Boolean.FALSE; }
            if (s.startsWith("null", i)) { i += 4; return null; }
            int j = i;
            while (i < s.length() && "+-0123456789.eE".indexOf(s.charAt(i)) >= 0) i++;
            return Double.parseDouble(s.substring(j, i));
        }
        String string() {
            StringBuilder b = new StringBuilder();
            i++;
            while (s.charAt(i) != '"') {
                char c = s.charAt(i++);
                if (c == '\\') {
                    char e = s.charAt(i++);
                    if (e == 'u') { b.append((char) Integer.parseInt(s.substring(i, i + 4), 16)); i += 4; }
                    else b.append(e == 'n' ? '\n' : e == 't' ? '\t' : e);
                } else b.append(c);
            }
            i++;
            return b.toString();
        }
    }
}
