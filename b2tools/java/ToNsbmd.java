import ctrmap.formats.generic.collada.DAE;
import ctrmap.formats.generic.xobj.OBJFile;
import ctrmap.formats.ntr.nitrowriter.common.NNSWriterLogger;
import ctrmap.formats.ntr.nitrowriter.nsbmd.NSBMDExportSettings;
import ctrmap.formats.ntr.nitrowriter.nsbmd.NSBMDWriter;
import ctrmap.formats.ntr.nitrowriter.nsbtx.NSBTXWriter;
import ctrmap.renderer.scene.model.Face;
import ctrmap.renderer.scene.model.Mesh;
import ctrmap.renderer.scene.model.Model;
import ctrmap.renderer.scene.model.PrimitiveType;
import ctrmap.renderer.scene.model.Vertex;
import ctrmap.renderer.scene.model.draw.vtxlist.VertexArrayList;
import ctrmap.renderer.scene.texturing.Texture;
import ctrmap.renderer.scenegraph.G3DResource;
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Convert a DAE/OBJ model to a Nitro NSBMD using CTRMapV's own writer (no Nintendo SDK tools).
 *
 *   java -cp work/java:tools/CTRMap.jar:tools/ctrmap-plugins/CTRMapV-1.4.1.jar ToNsbmd IN.dae OUT.nsbmd PALETTES.txt [OUT.nsbtx]
 *
 * PALETTES.txt has one "texture palette" pair per line. Every texture the model uses must be listed, so each
 * material binds to the palette the game's texture file actually holds (usually texture_pl, not always).
 * Without OUT.nsbtx the model is written without textures, as the game's map chunks and buildings are.
 *
 *   java ... ToNsbmd --batch LIST.txt PALETTES.txt      (LIST: one "IN.dae OUT.nsbmd" pair per line; one JVM start)
 *
 * A leading --vcol writes the DAE's vertex colours instead of its normals (unlit, like Black 2's own interior rooms,
 * whose shading is baked into vertex colours; b2tools/models_interior.py). Without it: normals, as before.
 * A leading --tex also puts the model's textures (its PNGs, converted by CTRMapV's texture writer) inside the NSBMD,
 * as Black 2's stand-alone models carry theirs (the trainer card's 3D badges: b2tools/trainer_card_models.py).
 *
 * A leading --quads draws each pair of triangles that make one flat quad (b2tools/dae.py's Model.quad: two triangles
 * in a row sharing a diagonal, coplanar, convex, one affine texture / colour mapping) as ONE DS quad, as Black 2's own
 * map models are drawn. The DS keeps at most 2048 polygons a frame (a quad is one, like a triangle): Fortree's
 * busiest views filled them with the map, and the people, drawn after it, vanished on a DS (notes/WORLD.md
 * "The DS's 2048 polygons a frame").
 * The surfaces, textures and lighting are the same; only the display list changes (fewer polygons, fewer vertices,
 * and most models fewer bytes; a few strip-heavy ones a little more: world.py chunk_bytes checks the bigger of the two
 * against the chunk buffer, so chunk_fit decides exactly as with triangles).
 */
public class ToNsbmd {
    static boolean vcol = false;
    static boolean tex = false;
    static boolean quads = false;

    public static void main(String[] a) throws Exception {
        while (a.length > 0 && (a[0].equals("--vcol") || a[0].equals("--tex") || a[0].equals("--quads"))) {
            if (a[0].equals("--vcol")) vcol = true; else if (a[0].equals("--tex")) tex = true; else quads = true;
            a = java.util.Arrays.copyOfRange(a, 1, a.length);
        }
        if (a[0].equals("--batch")) {
            for (String line : Files.readAllLines(Paths.get(a[1]))) {
                String[] p = line.trim().split("\\s+");
                if (p.length == 2) convert(new String[] {p[0], p[1], a[2]});
            }
            return;
        }
        convert(a);
    }

    static void convert(String[] a) throws Exception {
        File in = new File(a[0]);
        G3DResource res = in.getName().toLowerCase().endsWith(".dae") ? new DAE(in).toGeneric() : new OBJFile(in).toGeneric();
        Map<String, String> pal = new HashMap<>();
        for (String line : Files.readAllLines(Paths.get(a[2]))) {
            String[] p = line.trim().split("\\s+");
            if (p.length == 2 && !p[0].startsWith("#")) pal.put(p[0], p[1]);
        }
        List<Texture> texs = res.textures;
        StringBuilder missing = new StringBuilder();
        for (Texture t : texs) {
            String p = pal.get(t.name);
            if (p == null) { missing.append(' ').append(t.name); continue; }
            t.metaData.putValue("IdxFormatPaletteName", p);
        }
        if (missing.length() > 0) {
            System.err.println(a[0] + ": no palette listed for:" + missing);
            System.exit(2);
        }
        boolean withTex = a.length > 3;
        // (includeModels, includeTextures, preferVColOverNormal, makePolystrips, minPolystripPrims, jointsAsVisGroups, omitUnusedTextures)
        NSBMDExportSettings s = new NSBMDExportSettings(true, tex, vcol, true, -1, true, true);
        byte[] mdl = new NSBMDWriter(res, s, new NNSWriterLogger.DummyLogger()).writeToMemory();
        String note = "";
        if (quads) {
            // the same model with its flat triangle pairs as quads; the size as triangles is printed too, for world.py
            // chunk_bytes (Black 2's chunk buffer: it checks the bigger of the two, so chunk_fit decides as before)
            G3DResource qres = in.getName().toLowerCase().endsWith(".dae") ? new DAE(in).toGeneric() : new OBJFile(in).toGeneric();
            for (Texture t : qres.textures) {
                String p = pal.get(t.name);
                if (p != null) t.metaData.putValue("IdxFormatPaletteName", p);
            }
            int merged = quadify(qres);
            if (merged > 0) {
                note = ", " + merged + " triangle pairs drawn as quads (" + mdl.length + " bytes as triangles)";
                mdl = new NSBMDWriter(qres, s, new NNSWriterLogger.DummyLogger()).writeToMemory();
            }
        }
        Files.write(Paths.get(a[1]), mdl);
        System.out.println(a[1] + ": " + mdl.length + " bytes, " + res.models.size() + " model(s), " + texs.size() + " textures bound by name" + note);
        if (withTex) {
            byte[] tex = new NSBTXWriter(texs, new NNSWriterLogger.DummyLogger()).writeToMemory();
            Files.write(Paths.get(a[3]), tex);
            System.out.println(a[3] + ": " + tex.length + " bytes");
        }
    }

    // ---- --quads: triangle pairs -> DS quads --------------------------------------------------------------------
    static final float POS_EPS = 1e-3f, PLANE_EPS = 0.02f, ATTR_EPS = 2e-3f, COL_EPS = 1.5f;

    /** Every TRIS mesh: two faces in a row that share an edge (in opposite directions) and form a flat, convex quad
     *  with one affine mapping of texture coordinates, colour and normal become one QUADS face (same material, in a
     *  mesh of their own beside it). Returns the number of pairs merged. */
    static int quadify(G3DResource res) {
        int merged = 0;
        for (Model mdl : res.models) {
            List<Mesh> added = new ArrayList<>();
            for (Mesh m : new ArrayList<>(mdl.meshes)) {
                if (m.primitiveType != PrimitiveType.TRIS) continue;
                List<Vertex[]> faces = new ArrayList<>();
                for (Face f : m.faces()) faces.add(f.vertices);
                List<Vertex> tri = new ArrayList<>(), quad = new ArrayList<>();
                for (int i = 0; i < faces.size(); i++) {
                    Vertex[] q = i + 1 < faces.size() ? pair(faces.get(i), faces.get(i + 1)) : null;
                    if (q != null) {
                        for (Vertex v : q) quad.add(v);
                        i++; merged++;
                    } else {
                        for (Vertex v : faces.get(i)) tri.add(v);
                    }
                }
                if (quad.isEmpty()) continue;
                Mesh qm = new Mesh(m);
                qm.name = m.name + "_q";
                qm.primitiveType = PrimitiveType.QUADS;
                qm.useIBO = false;
                qm.vertices = new VertexArrayList(quad);
                if (tri.isEmpty()) {
                    mdl.meshes.remove(m);
                } else {
                    m.useIBO = false;
                    m.vertices = new VertexArrayList(tri);
                }
                added.add(qm);
            }
            for (Mesh qm : added) mdl.addMesh(qm);
        }
        return merged;
    }

    /** (a b c) and the next face sharing one of its edges reversed -> the quad's 4 vertices in order, or null. */
    static Vertex[] pair(Vertex[] f, Vertex[] g) {
        if (f.length != 3 || g.length != 3) return null;
        for (int i = 0; i < 3; i++) {
            Vertex x0 = f[(i + 1) % 3], x1 = f[(i + 2) % 3], x2 = f[i];     // f's edge x2 -> x0 is the shared one
            for (int j = 0; j < 3; j++) {
                // g rotated to (x0, x2, y): its edge x0 -> x2 is f's x2 -> x0 reversed
                if (same(g[j], x0) && same(g[(j + 1) % 3], x2)) {
                    Vertex y = g[(j + 2) % 3];
                    Vertex[] q = {x0, x1, x2, y};
                    return flatQuad(q) ? q : null;
                }
            }
        }
        return null;
    }

    static boolean same(Vertex a, Vertex b) {
        if (Math.abs(a.position.x - b.position.x) > POS_EPS || Math.abs(a.position.y - b.position.y) > POS_EPS
            || Math.abs(a.position.z - b.position.z) > POS_EPS) return false;
        return attrsEqual(a, b);
    }

    static boolean attrsEqual(Vertex a, Vertex b) {
        if ((a.normal == null) != (b.normal == null) || (a.color == null) != (b.color == null)) return false;
        if (a.normal != null && (Math.abs(a.normal.x - b.normal.x) > ATTR_EPS || Math.abs(a.normal.y - b.normal.y) > ATTR_EPS
                                 || Math.abs(a.normal.z - b.normal.z) > ATTR_EPS)) return false;
        if (a.color != null && (a.color.r != b.color.r || a.color.g != b.color.g || a.color.b != b.color.b || a.color.a != b.color.a)) return false;
        int n = Math.max(a.uv == null ? 0 : a.uv.length, b.uv == null ? 0 : b.uv.length);
        for (int k = 0; k < n; k++) {
            Object ua = a.uv != null && k < a.uv.length ? a.uv[k] : null, ub = b.uv != null && k < b.uv.length ? b.uv[k] : null;
            if ((ua == null) != (ub == null)) return false;
            if (ua != null && (Math.abs(a.uv[k].x - b.uv[k].x) > ATTR_EPS || Math.abs(a.uv[k].y - b.uv[k].y) > ATTR_EPS)) return false;
        }
        return true;
    }

    /** q = (x0 x1 x2 y): y in the plane of x0 x1 x2, the quad strictly convex with the triangles' winding, and y's
     *  texture coordinates, colour and normal what the affine map of (x0 x1 x2) gives there. */
    static boolean flatQuad(Vertex[] q) {
        double[][] p = new double[4][];
        for (int k = 0; k < 4; k++) p[k] = new double[] {q[k].position.x, q[k].position.y, q[k].position.z};
        double[] e1 = sub(p[1], p[0]), e2 = sub(p[2], p[0]), n = cross(e1, e2);
        double nl = Math.sqrt(dot(n, n));
        if (nl < 1e-6) return false;
        double[] nu = {n[0] / nl, n[1] / nl, n[2] / nl};
        if (Math.abs(dot(sub(p[3], p[0]), nu)) > PLANE_EPS) return false;
        for (int k = 0; k < 4; k++) {                                   // convex: every corner turns the same way
            double[] c = cross(sub(p[(k + 1) % 4], p[k]), sub(p[(k + 2) % 4], p[(k + 1) % 4]));
            if (dot(c, nu) <= 1e-6 * nl) return false;
        }
        // y = x0 + s e1 + t e2 (least squares in the plane): its attributes must be a0 + s (a1 - a0) + t (a2 - a0)
        double[] d = sub(p[3], p[0]);
        double a11 = dot(e1, e1), a12 = dot(e1, e2), a22 = dot(e2, e2), b1 = dot(d, e1), b2 = dot(d, e2);
        double det = a11 * a22 - a12 * a12;
        if (Math.abs(det) < 1e-9) return false;
        double s = (b1 * a22 - b2 * a12) / det, t = (a11 * b2 - a12 * b1) / det;
        Vertex v0 = q[0], v1 = q[1], v2 = q[2], y = q[3];
        if (v0.uv != null) {
            for (int k = 0; k < v0.uv.length; k++) {
                if (v0.uv[k] == null || v1.uv[k] == null || v2.uv[k] == null || y.uv == null || k >= y.uv.length || y.uv[k] == null) continue;
                double u = v0.uv[k].x + s * (v1.uv[k].x - v0.uv[k].x) + t * (v2.uv[k].x - v0.uv[k].x);
                double v = v0.uv[k].y + s * (v1.uv[k].y - v0.uv[k].y) + t * (v2.uv[k].y - v0.uv[k].y);
                if (Math.abs(u - y.uv[k].x) > ATTR_EPS || Math.abs(v - y.uv[k].y) > ATTR_EPS) return false;
            }
        }
        if (v0.color != null && y.color != null) {
            double[] c0 = {v0.color.r, v0.color.g, v0.color.b, v0.color.a}, c1 = {v1.color.r, v1.color.g, v1.color.b, v1.color.a},
                     c2 = {v2.color.r, v2.color.g, v2.color.b, v2.color.a}, cy = {y.color.r, y.color.g, y.color.b, y.color.a};
            for (int k = 0; k < 4; k++)
                if (Math.abs(c0[k] + s * (c1[k] - c0[k]) + t * (c2[k] - c0[k]) - cy[k]) > COL_EPS) return false;
        }
        if (v0.normal != null && y.normal != null) {                     // (the DAE's flat normals: all four the same)
            if (!attrsNormal(v0, v1) || !attrsNormal(v0, v2) || !attrsNormal(v0, y)) return false;
        }
        return true;
    }

    static boolean attrsNormal(Vertex a, Vertex b) {
        return b.normal != null && Math.abs(a.normal.x - b.normal.x) <= ATTR_EPS && Math.abs(a.normal.y - b.normal.y) <= ATTR_EPS
               && Math.abs(a.normal.z - b.normal.z) <= ATTR_EPS;
    }

    static double[] sub(double[] a, double[] b) { return new double[] {a[0] - b[0], a[1] - b[1], a[2] - b[2]}; }
    static double dot(double[] a, double[] b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
    static double[] cross(double[] a, double[] b) {
        return new double[] {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]};
    }
}
