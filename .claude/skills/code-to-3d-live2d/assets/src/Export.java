import io.github.psd2live.format.compile.ExportOptions;
import io.github.psd2live.format.model.*;
import io.github.psd2live.targets.cubism.Cmo3Target;
import io.github.psd2live.targets.cubism.Moc3Target;
import org.umamo.format.cmo3.Cmo3;
import org.umamo.format.cmo3.model.custom.CModelSource;
import org.umamo.interop.cmo3.Cmo3Import;
import kotlinx.serialization.json.*;

import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

// 把画布上的网格与关键形直接传入本机 PSD2Live 的编码器，不走自动绑定。
public class Export {
    static final Rgb WHITE = Rgb.Companion.getWhite();
    static final Rgb BLACK = Rgb.Companion.getBlack();
    static int width, height;

    static String text(JsonObject data, String key) {
        JsonElement value = data.get(key);
        if (value == null || value instanceof JsonNull) return null;
        return ((JsonPrimitive) value).getContent();
    }

    static float[] numbers(JsonElement value) {
        JsonArray array = (JsonArray) value;
        float[] result = new float[array.size()];
        for (int i = 0; i < result.length; i++) result[i] = Float.parseFloat(array.get(i).toString());
        return result;
    }

    // 每个父变形器的默认形都覆盖整个画布，子节点坐标要归一化到该矩形。
    static float[] positions(JsonObject data, String parent) {
        float[] xy = numbers(data.get("vertices"));
        if (parent != null) {
            for (int i = 0; i < xy.length; i += 2) {
                xy[i] /= width;
                xy[i + 1] /= height;
            }
        }
        return xy;
    }

    static Ints coordinate(int index, List<KeyAxis> axes) {
        // Python product 生成关键形时，最后一个参数的索引变化最快。
        int[] indices = new int[axes.size()];
        for (int i = axes.size() - 1; i >= 0; i--) {
            int n = axes.get(i).getKeys().getSize();
            indices[i] = index % n;
            index /= n;
        }
        return Ints.Companion.wrap(indices);
    }

    // 为编辑工程保留每个部件的独立原始材质。运行时仍共享一张图集。
    static void addMaterial(BufferedImage image, JsonObject data, float[] uv,
                            List<SourceLayer> sources, List<TextureTile> tiles, List<TileArt> art) {
        String id = text(data, "id");
        float[] xy = numbers(data.get("vertices"));
        int left = width, top = height;
        for (int i = 0; i < xy.length; i += 2) {
            left = Math.min(left, Math.round(xy[i]));
            top = Math.min(top, Math.round(xy[i + 1]));
        }

        // rig.py 按行排列顶点，首尾 UV 对应图块左上、右下像素的中心。
        int x = (int) (uv[0] * image.getWidth());
        int y = (int) (uv[1] * image.getHeight());
        int w = (int) (uv[uv.length - 2] * image.getWidth()) - x + 1;
        int h = (int) (uv[uv.length - 1] * image.getHeight()) - y + 1;
        byte[] rgba = new byte[w * h * 4];
        int pos = 0;
        for (int pixel : image.getRGB(x, y, w, h, null, 0, w)) {
            rgba[pos++] = (byte) (pixel >> 16);
            rgba[pos++] = (byte) (pixel >> 8);
            rgba[pos++] = (byte) pixel;
            rgba[pos++] = (byte) (pixel >> 24);
        }
        sources.add(new SourceLayer(id, id, "", left, top, w, h, true, true, null, false, false, false));
        tiles.add(new TextureTile(id, id, w, h, new TilePlacement(0, x, y, 1, 1, 0),
                new SourceRef("Code", id, true), false, null));
        art.add(new TileArt(id, w, h, Bytes.Companion.wrap(rgba)));
    }

    // 读取与运行模型相同的三次贝塞尔控制点，保留可编辑的动作时间线。
    static List<Clip> readClips(JsonArray actions) {
        var clips = new ArrayList<Clip>();
        for (var item : actions) {
            JsonObject action = (JsonObject) item;
            String name = text(action, "name");
            String id = text(action, "id");
            float duration = Float.parseFloat(text(action, "duration"));
            var curves = new ArrayList<Curve>();
            for (var track : (JsonArray) action.get("curves")) {
                JsonObject curve = (JsonObject) track;
                float[] keys = numbers(curve.get("Segments"));
                var segments = new ArrayList<CurveSegment>();
                // 前两个值是起点，其后每七个值为段类型、两个控制点和终点。
                for (int i = 2; i < keys.length; i += 7) {
                    segments.add(new CurveSegment.Bezier(keys[i + 1], keys[i + 2], keys[i + 3],
                            keys[i + 4], keys[i + 5], keys[i + 6]));
                }
                curves.add(new Curve(text(curve, "Id"), keys[0], keys[1], segments, null, null));
            }
            clips.add(new Clip(id, name, name, id + ".motion3.json", duration, 30, false,
                    0.12f, 0.15f, curves, List.of(), List.of()));
        }
        return clips;
    }

    static RigIR build(JsonObject rig, String slug, List<Clip> clips) throws Exception {
        width = Integer.parseInt(text(rig, "width"));
        height = Integer.parseInt(text(rig, "height"));
        // Umamo 记录的是世界原点，编码为 Cubism 画布原点时会把 Y 轴反向。
        var canvas = new Canvas(width, height, width / 2f, -height / 2f, (float) width);
        var params = new ArrayList<Parameter>();
        var panel = new ArrayList<ParameterNode>();
        var defaults = new LinkedHashMap<String, Float>();
        for (var entry : ((JsonObject) rig.get("parameters")).entrySet()) {
            String id = entry.getKey();
            float[] range = numbers(entry.getValue());
            params.add(new Parameter(id, id, range[0], range[2], range[1], false, false, null));
            panel.add(new ParameterNode.Param(id));
            defaults.put(id, range[1]);
        }

        Path file = Path.of(text(rig, "texture"));
        var image = ImageIO.read(file.toFile());
        int w = image.getWidth(), h = image.getHeight();
        var sources = new ArrayList<SourceLayer>();
        var tiles = new ArrayList<TextureTile>();
        var art = new ArrayList<TileArt>();
        var warps = new ArrayList<Deformer>();
        var meshes = new ArrayList<Mesh>();
        var layers = new ArrayList<ChildRef>();
        var drawList = new ArrayList<RenderNode>();
        var pages = new LinkedHashMap<String, Integer>();
        for (String type : List.of("warps", "meshes")) {
            if (!rig.containsKey(type)) continue;
            boolean isWarp = type.equals("warps");
            for (var element : (JsonArray) rig.get(type)) {
                JsonObject data = (JsonObject) element;
                String id = text(data, "id");
                String parent = text(data, "parent");
                float[] base = positions(data, parent);
                var axes = new ArrayList<KeyAxis>();
                for (var axis : ((JsonObject) data.get("axes")).entrySet()) {
                    axes.add(new KeyAxis(axis.getKey(), Floats.Companion.wrap(numbers(axis.getValue()))));
                }
                var points = new ArrayList<KeyCell<LatticePoints>>();
                var offsets = new ArrayList<KeyCell<MeshOffsets>>();
                var opacity = new ArrayList<KeyCell<ChannelValue>>();
                int index = 0;
                for (var item : (JsonArray) data.get("forms")) {
                    JsonObject form = (JsonObject) item;
                    Ints key = coordinate(index++, axes);
                    float[] xy = positions(form, parent);
                    // 变形器保存控制点位置，网格保存相对默认顶点的偏移。
                    if (isWarp) {
                        points.add(new KeyCell<>(key, new LatticePoints(Floats.Companion.wrap(xy))));
                    } else {
                        for (int i = 0; i < xy.length; i++) xy[i] -= base[i];
                        offsets.add(new KeyCell<>(key, new MeshOffsets(Floats.Companion.wrap(xy))));
                    }
                    float alpha = form.containsKey("opacity") ? Float.parseFloat(text(form, "opacity")) : 1;
                    opacity.add(new KeyCell<>(key, new ChannelValue.Scalar(alpha)));
                }
                var channels = Map.of(Channel.OPACITY, new KeyGrid<>(axes, opacity));
                if (isWarp) {
                    int rows = Integer.parseInt(text(data, "rows"));
                    int cols = Integer.parseInt(text(data, "cols"));
                    warps.add(new Deformer.Warp(id, id, parent, null, rows, cols, true,
                            new KeyGrid<>(axes, points), channels, 1, WHITE, BLACK, true, true, true, List.of()));
                } else {
                    float[] uv = numbers(data.get("uv"));
                    addMaterial(image, data, uv, sources, tiles, art);
                    int[] indices = ((JsonArray) data.get("indices")).stream().mapToInt(n -> Integer.parseInt(n.toString())).toArray();
                    var geometry = new MeshGeometry(Floats.Companion.wrap(base), Floats.Companion.wrap(uv),
                            Ints.Companion.wrap(indices));
                    meshes.add(new Mesh(id, id, parent, ColorBlend.NORMAL, AlphaBlend.OVER, List.of(), false,
                            geometry, new KeyGrid<>(axes, offsets), channels, 300 + meshes.size(), 1, WHITE, BLACK,
                            false, true, true, null, 0, id, List.of(), ""));
                    layers.add(new ChildRef.MeshRef(id));
                    drawList.add(new RenderMesh(id));
                    pages.put(id, 0);
                }
            }
        }
        var texture = new TexturePage(image.getWidth(), image.getHeight(), Bytes.Companion.wrap(Files.readAllBytes(file)));
        var textures = new Textures(List.of(texture), pages, List.of(new PageSize(w, h)), tiles, true, 1, 1, art);
        var source = new SourceFile("Code", slug, null, "png", sources, null, null);
        var author = new Authoring("Cubism50", false, List.of(source), List.of(), List.of());
        var root = new RenderGroup(null, 0, drawList, Map.of(), new Composite());
        return new RigIR(canvas, params, List.of(), panel, List.of(), List.of(), layers, null, warps,
                meshes, List.of(), root, textures, new Physics(), clips, defaults, author, new AdvancedIR(), List.of());
    }

    public static void main(String[] args) throws Exception {
        String json = Files.readString(Path.of("work/encoder/export.json"));
        var config = (JsonObject) Json.Default.parseToJsonElement(json);
        String name = text(config, "name");
        String slug = text(config, "slug");
        var rig = Json.Default.parseToJsonElement(Files.readString(Path.of("work/rig.json")));
        var clips = new ArrayList<Clip>();
        RigIR model = build((JsonObject) rig, slug, clips);
        var options = new ExportOptions(slug, Map.of(), Map.of());
        var bundle = Moc3Target.INSTANCE.bundle(model, options);
        System.out.println(bundle.getReport());
        for (var file : bundle.getFiles()) {
            Path path = Path.of("output/Live2D").resolve(file.getName());
            Files.createDirectories(path.getParent());
            Files.write(path, file.getBytes());
        }
        // 动作文件由 motions.py 另外打包。这里只给编辑工程加入时间线。
        clips.addAll(readClips((JsonArray) config.get("clips")));
        var editor = new Cmo3Target();
        var projectOptions = new ExportOptions(name, Map.of(), Map.of());
        var editable = editor.convert(model, projectOptions);
        if (!clips.isEmpty()) {
            System.out.println("CAN3 动作数 " + clips.size() + "，转换损失 " + editor.can3Losses(model, projectOptions));
            var animation = editor.can3(model, projectOptions, editable);
            Files.write(Path.of("output", name + ".can3"), animation);
        }
        System.out.println(editable.getReport());
        var project = Path.of("output", name + ".cmo3").toFile();
        Cmo3.INSTANCE.write(editable.getModel(), project);
        var root = (CModelSource) Cmo3.INSTANCE.read(project).getRoot();
        var loaded = Cmo3Import.INSTANCE.fromModelSource(root, false);
        System.out.printf("编辑工程重读完成，共 %d 个网格、%d 个变形器、%d 个参数。%n",
                loaded.getDrawables().size(), loaded.getDeformers().size(), loaded.getParameters().size());
    }
}
