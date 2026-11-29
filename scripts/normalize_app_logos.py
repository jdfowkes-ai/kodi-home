"""Normalize launcher logos at build time, preserving their aspect ratios."""
from pathlib import Path
from PIL import Image
import cairosvg
import io
import ast
import base64

root = Path("addon/resources/app-logos")
out = root / "normalized-v4"
out.mkdir(exist_ok=True)
for path in sorted(root.iterdir()):
    if path.suffix.lower() not in (".png", ".svg"):
        continue
    if path.name == "paramount-plus.png":
        tree = ast.parse(Path("addon/plugin.py").read_text(encoding="utf-8"))
        value = next(ast.literal_eval(node.value) for node in tree.body
                     if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PARAMOUNT_PLUS_MARK_B64" for t in node.targets))
        image = Image.open(io.BytesIO(base64.b64decode(value))).convert("RGBA")
    elif path.suffix == ".svg":
        image = Image.open(io.BytesIO(cairosvg.svg2png(url=str(path)))).convert("RGBA")
    else:
        image = Image.open(path).convert("RGBA")
    # Extract the original brand marks from the existing transparent wordmarks.
    if path.stem in ("apple-tv", "itvx"):
        alpha = image.getchannel("A")
        bbox = alpha.getbbox()
        if bbox:
            image = image.crop(bbox)
            # Find the transparent vertical gap between the symbol and lettering.
            alpha = image.getchannel("A")
            occupied = [alpha.crop((x, 0, x+1, image.height)).getbbox() is not None
                        for x in range(image.width)]
            gaps = []
            start = None
            for x, used in enumerate(occupied + [True]):
                if not used and start is None:
                    start = x
                elif used and start is not None:
                    if start > image.width * .12 and x < image.width * .95:
                        gaps.append((start, x))
                    start = None
            if path.stem == "apple-tv":
                candidates = [(a,b) for a,b in gaps if .25 < a/image.width < .65]
                if candidates:
                    cut = max(candidates, key=lambda g: g[1]-g[0])[0]
                    image = image.crop((0, 0, cut, image.height))
            else:
                candidates = [(a,b) for a,b in gaps if .50 < b/image.width < .85]
                if candidates:
                    cut = max(candidates, key=lambda g: g[1]-g[0])[1]
                else:
                    cut = round(image.width * .60)
                image = image.crop((cut, 0, image.width, image.height))
    bounds = image.getchannel("A").getbbox()
    if not bounds:
        raise ValueError(f"Empty logo: {path}")
    print(f"{path.name}: {image.size}, visible bounds {bounds}")
    image = image.crop(bounds)
    # Keep launcher marks monochrome while retaining their original alpha edges.
    alpha = image.getchannel("A")
    image = Image.new("RGBA", image.size, "white")
    image.putalpha(alpha)
    max_w, max_h = (440, 420)
    image.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    # Upscale small assets as well, within the same bounding box.
    scale = min(max_w / image.width, max_h / image.height)
    image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (512, 512))
    canvas.alpha_composite(image, ((512-image.width)//2, (512-image.height)//2))
    canvas.save(out / (path.stem + ".png"))

# Hub tiles use the same canvas and white monochrome artwork.
from PIL import ImageDraw, ImageFont
font = ImageFont.truetype("DejaVuSans-Bold.ttf", 44)
for key, lines in {"movies": ["Movie", "Library"], "tv": ["TV", "Library"], "pvr": ["Live TV"], "recordings": ["Recordings"], "music": ["Music"], "favourites": ["Favourites"], "games": ["Games"]}.items():
    canvas = Image.new("RGBA", (512, 512))
    draw = ImageDraw.Draw(canvas)
    draw.multiline_text((256, 256), "\n".join(lines), font=font, fill="white", anchor="mm", align="center", spacing=8)
    canvas.save(out / ("hub-" + key + ".png"))

# Rounded hub artwork
from PIL import ImageChops
hub_marks = {"movies":"<rect x=\"10\" y=\"35\" width=\"80\" height=\"55\" rx=\"10\"/><path d=\"M10 25L80 8L87 29L16 45Z\"/><path d=\"M42 48L66 62L42 76Z\" fill=\"black\"/>","tv":"<rect x=\"9\" y=\"12\" width=\"82\" height=\"60\" rx=\"13\"/><path d=\"M40 25L67 42L40 59Z\" fill=\"black\"/><path d=\"M34 85H66\" stroke=\"white\" stroke-width=\"8\" stroke-linecap=\"round\"/>","kids":"<path d=\"M50 8L63 32L90 36L71 55L75 82L50 69L25 82L29 55L10 36L37 32Z\" stroke=\"white\" stroke-width=\"5\" stroke-linejoin=\"round\"/><circle cx=\"40\" cy=\"45\" r=\"3\" fill=\"black\"/><circle cx=\"60\" cy=\"45\" r=\"3\" fill=\"black\"/><path d=\"M40 55Q50 66 60 55\" stroke=\"black\" stroke-width=\"4\" fill=\"none\"/>","networks":"<rect x=\"9\" y=\"12\" width=\"36\" height=\"32\" rx=\"8\"/><path d=\"M22 20l13 8 -13 8Z\" fill=\"black\"/><rect x=\"55\" y=\"12\" width=\"36\" height=\"32\" rx=\"8\"/><path d=\"M68 20l13 8 -13 8Z\" fill=\"black\"/><rect x=\"9\" y=\"56\" width=\"36\" height=\"32\" rx=\"8\"/><path d=\"M22 64l13 8 -13 8Z\" fill=\"black\"/><rect x=\"55\" y=\"56\" width=\"36\" height=\"32\" rx=\"8\"/><path d=\"M68 64l13 8 -13 8Z\" fill=\"black\"/>","pvr":"<circle cx=\"50\" cy=\"35\" r=\"9\"/><path d=\"M30 15Q10 35 30 55M70 15Q90 35 70 55M17 5Q-9 35 17 65M83 5Q109 35 83 65\" stroke=\"white\" stroke-width=\"6\" fill=\"none\" stroke-linecap=\"round\"/><path d=\"M50 48L29 91H71Z\"/>","music":"<path d=\"M16 58V45A34 34 0 0 1 84 45V58\" stroke=\"white\" stroke-width=\"10\" fill=\"none\"/><rect x=\"9\" y=\"48\" width=\"24\" height=\"38\" rx=\"9\"/><rect x=\"67\" y=\"48\" width=\"24\" height=\"38\" rx=\"9\"/>","games":"<path d=\"M29 25H71Q89 25 94 65Q98 87 80 82L63 67H37L20 82Q2 87 6 65Q11 25 29 25Z\"/><path d=\"M30 36V58M19 47H41\" stroke=\"black\" stroke-width=\"7\"/><circle cx=\"70\" cy=\"40\" r=\"5\" fill=\"black\"/><circle cx=\"81\" cy=\"51\" r=\"5\" fill=\"black\"/>","favourites":"<path d=\"M50 88L13 49C-8 17 28 0 50 28C72 0 108 17 87 49Z\"/>","documentaries":"<circle cx=\"50\" cy=\"50\" r=\"42\"/><path d=\"M19 24L42 17L50 29L38 42L43 52L27 57L14 43ZM57 44L80 35L89 51L74 65L67 83L53 71L48 54Z\" fill=\"black\"/>","custom":"<rect x=\"10\" y=\"10\" width=\"35\" height=\"35\" rx=\"9\"/><rect x=\"55\" y=\"10\" width=\"35\" height=\"35\" rx=\"9\"/><rect x=\"10\" y=\"55\" width=\"35\" height=\"35\" rx=\"9\"/><rect x=\"55\" y=\"55\" width=\"35\" height=\"35\" rx=\"9\"/>"}
hub_marks.update({"movies":"<g><circle cx=\"25\" cy=\"29\" r=\"13\"/><circle cx=\"43\" cy=\"18\" r=\"14\"/><circle cx=\"62\" cy=\"20\" r=\"14\"/><circle cx=\"77\" cy=\"31\" r=\"13\"/><circle cx=\"48\" cy=\"35\" r=\"15\"/><path d=\"M13 40H87L75 94H25Z\"/></g><path d=\"M29 47L36 86M50 47V86M71 47L64 86\" stroke=\"black\" stroke-width=\"8\" stroke-linecap=\"round\"/>","tv":"<rect x=\"7\" y=\"24\" width=\"86\" height=\"62\" rx=\"12\"/><rect x=\"16\" y=\"33\" width=\"57\" height=\"44\" rx=\"9\" fill=\"black\"/><path d=\"M35 4L50 24L68 4\" fill=\"none\" stroke=\"white\" stroke-width=\"6\" stroke-linecap=\"round\"/><circle cx=\"83\" cy=\"45\" r=\"4\" fill=\"black\"/><circle cx=\"83\" cy=\"61\" r=\"4\" fill=\"black\"/>","kids":"<circle cx=\"29\" cy=\"21\" r=\"12\"/><circle cx=\"70\" cy=\"26\" r=\"11\"/><path d=\"M18 39Q29 33 40 39L41 65H17ZM60 43Q70 37 80 43L87 70H53Z\"/><g stroke=\"white\" stroke-linecap=\"round\" fill=\"none\"><path d=\"M20 42L10 61M38 42L49 57M61 46L49 57M79 46L90 63\" stroke-width=\"8\"/><path d=\"M23 62V91M35 62V91M64 68V91M76 68V91\" stroke-width=\"9\"/></g>","networks":"<path d=\"M10 20L75 85Q17 100 10 20Z\"/><path d=\"M43 52L69 25M40 75L30 94H75\" stroke=\"white\" stroke-width=\"9\" stroke-linecap=\"round\" fill=\"none\"/><circle cx=\"70\" cy=\"24\" r=\"8\"/><path d=\"M71 8Q89 9 91 29M76 0Q99 3 100 25\" stroke=\"white\" stroke-width=\"5\" fill=\"none\"/>"})
for key, mark in hub_marks.items():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" fill="white">' + mark + '</svg>'
    image = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), output_width=440, output_height=440))).convert('RGBA')
    alpha = ImageChops.multiply(image.getchannel('A'), image.convert('L'))
    image = Image.new('RGBA', image.size, 'white')
    image.putalpha(alpha)
    canvas = Image.new('RGBA', (512,512))
    canvas.alpha_composite(image, (36,36))
    canvas.save(out / ('hub-entertainment-' + key + '.png'))

# Dedicated monochrome launcher marks; separate cache namespace from hubs.
app_marks = {"itvx":"<path d=\"M8 8H32L50 34L68 8H92L63 50L92 92H68L50 66L32 92H8L37 50Z\"/>","xbox":"<circle cx=\"50\" cy=\"50\" r=\"46\"/><path d=\"M15 21Q36 15 50 32Q64 15 85 21Q65 24 58 40Q85 68 81 84Q65 58 50 48Q35 58 19 84Q15 68 42 40Q35 24 15 21Z\" fill=\"black\"/>","google-play-store":"<path d=\"M12 8L54 49L12 91Z M17 5L70 35L58 46Z M17 95L58 54L70 65Z M62 50L75 38L94 49L75 62Z\"/>","stremio":"<path fill-rule=\"evenodd\" d=\"M50 3L97 50L50 97L3 50ZM37 28V72L73 50Z\"/>","prime-video":"<path d=\"M5 39Q47 76 86 39L82 52Q45 88 5 46Z M72 32Q88 23 97 32Q99 48 87 59L90 39Z\"/>","netflix":"<path d=\"M20 5H39V95H20ZM61 5H80V95H61ZM20 5H40L80 95H60Z\"/>","geforce-now":"<path d=\"M4 44Q46 5 95 30V79H38Q15 74 4 53L16 44Q29 67 55 67H82V40Q50 23 22 48L32 56Q49 40 66 48V59H55V54Q46 50 39 59L29 62Q12 55 4 44Z\"/>"}
app_marks.update({
    "bbc-iplayer": '<path d="M12 18Q8 15 8 23V77Q8 85 16 80L57 53Q62 50 57 46Z M40 5Q35 2 35 10V27L77 53Q83 57 89 51Q96 45 88 39Z M40 73V90Q40 98 48 93L89 66Q97 60 89 54L82 50Z"/>',
    "disney-plus": '<path d="M9 24Q2 13 23 10Q69 4 91 34Q113 72 63 82Q26 90 18 63Q15 49 46 46Q76 43 75 57Q74 64 65 64" stroke="white" stroke-width="7" stroke-linecap="round" fill="none"/><path d="M43 29Q49 25 50 39L48 87Q43 99 39 87L40 43Z"/>',
})
app_out = root / "normalized-v5"
app_out.mkdir(exist_ok=True)
for path in out.glob("*.png"):
    if not path.stem.startswith("hub-"):
        (app_out / path.name).write_bytes(path.read_bytes())
for key, mark in app_marks.items():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" fill="white">' + mark + '</svg>'
    image = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), output_width=440, output_height=440))).convert("RGBA")
    alpha = ImageChops.multiply(image.getchannel("A"), image.convert("L"))
    image = Image.new("RGBA", image.size, "white")
    image.putalpha(alpha)
    image = image.crop(alpha.getbbox())
    image.thumbnail((440,420), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (512,512))
    canvas.alpha_composite(image, ((512-image.width)//2,(512-image.height)//2))
    canvas.save(app_out / (key + ".png"))

# Approved original vectors, rendered without stretching.
import json
approved = json.loads((root / "approved-vectors.json").read_text())
assert len(approved) == 15
final_out = root / "normalized-v6"
final_out.mkdir(exist_ok=True)
for key, svg in approved.items():
    image = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), scale=16))).convert("RGBA")
    alpha = image.getchannel("A")
    bounds = alpha.getbbox()
    assert bounds, key
    alpha = alpha.crop(bounds)
    w, h = alpha.size
    factor = min(440/w, 420/h)
    size = (max(1, round(w*factor)), max(1, round(h*factor)))
    assert abs(size[0]-w*factor)<=0.5 and abs(size[1]-h*factor)<=0.5
    mark = Image.new("RGBA", size, "white")
    mark.putalpha(alpha.resize(size, Image.Resampling.LANCZOS))
    canvas = Image.new("RGBA", (512,512))
    canvas.alpha_composite(mark, ((512-size[0])//2,(512-size[1])//2))
    canvas.save(final_out / (key+".png"))

# Normalize hub symbols independently; leave approved app artwork untouched.
hub_out = root / "normalized-hubs-v7"
hub_out.mkdir(exist_ok=True)
for path in out.glob("hub-entertainment-*.png"):
    alpha = Image.open(path).convert("RGBA").getchannel("A")
    alpha = alpha.crop(alpha.getbbox())
    w, h = alpha.size
    factor = min(470/w, 470/h)
    size = (round(w*factor), round(h*factor))
    mark = Image.new("RGBA", size, "white")
    mark.putalpha(alpha.resize(size, Image.Resampling.LANCZOS))
    canvas = Image.new("RGBA", (512,512))
    canvas.alpha_composite(mark, ((512-size[0])//2,(512-size[1])//2))
    canvas.save(hub_out / path.name)
