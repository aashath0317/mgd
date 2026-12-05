"""curriculum.py: the lessons of training mode, from one eased move to scenes that are linked.

Each lesson names what to look for in the library (`pick`), says what the technique is, and has quiz questions.
The numbers of a lesson are never written here: they come from the reference example that `train.py` picks.
From those numbers a *plan* is made (`plan`): the layers and keys of a rebuild with placeholder shapes. The After
Effects steps (`steps`) and the worked answer (`spec`, a motion spec for build.py) are both written from that one
plan, so the text and the answer cannot disagree.
"""
import math

LEAD, HOLD = 10, 20                      # still frames before the first key and after the last one
W, H = 1920, 1080
LINEAR = [0.0, 0.0, 1.0, 1.0]
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0), "up-left": (-1, -1), "up-right": (1, -1),
        "down-left": (-1, 1), "down-right": (1, 1)}
PALETTE = {"bg": "#F5F6FA", "ink": "#12142B", "brand": "#3D5AFE", "white": "#FFFFFF", "muted": "#C9CEDD", "dark": "#12142B", "accent": "#FF7A59"}
FONTS = {"head": {"family": "Inter 24pt", "style": "SemiBold"}}
OUT = {"strong ease-out", "expo-out", "ease-out"}
IN = {"strong ease-in", "expo-in", "ease-in"}
SLIDES = ["slide up", "slide down", "slide left", "slide right"]

LEVELS = {1: "One element, one curve", 2: "The character of a curve", 3: "Several elements, text and photos",
          4: "Camera and transitions", 5: "Scenes that belong together"}

# pick: how train.py finds the reference example.
#   move:       styles (exact names) or style_has (all words), prop, classes, ms [lo, hi], plus min_overshoot / min_anticipation / arc
#   stagger:    style prefix
#   camera:     what
#   transition: types (type guesses) and/or link (one strong link that must be present)
#   text:       style word;  counter: nothing;  slot: a photo slot that comes in with a scale move
LESSONS = [
    {"id": "L01", "level": 1, "title": "Slide-up entrance with ease-out", "kind": "move",
     "pick": {"styles": ["entrance: slide up"], "prop": "position", "classes": OUT, "ms": [320, 760]},
     "idea": "A card, a line or a button rises into place and settles. It starts fast and slows down, so the eye lands on where it stops. "
             "It is the most common entrance in the library. The whole lesson is two keyframes and one curve.",
     "watch": ["The element is already moving at full speed on its first frame. It never speeds up.", "Most of the distance is covered in the first third of the time.",
               "The last frames move less than a pixel each: that slow tail is what makes it feel soft."],
     "quiz": [("Where does an ease-out move spend most of its time?", "Near the end, slowing down", ["Near the start, speeding up", "Evenly, at one speed", "In the middle, at top speed"],
               "Ease-out means it eases out of the motion: fast first, slow last."),
              ("Why separate the dimensions of Position before easing it?", "Each axis then gets its own value graph and its own ease", ["It makes the render faster", "Position cannot be keyframed otherwise", "It turns motion blur on"],
               "An unseparated Position is one path with one speed. Separated, X and Y are plain numbers you can ease and overshoot.")]},
    {"id": "L02", "level": 1, "title": "Fade and slide together", "kind": "move",
     "pick": {"styles": [f"entrance: {s} + fade" for s in SLIDES], "prop": "position", "classes": OUT, "ms": [320, 900], "need": ["opacity"]},
     "idea": "The same slide, with opacity rising at the start. The fade is short and the slide is long: the element is fully visible long before it stops.",
     "watch": ["The fade is over within the first few frames.", "The slide keeps going after the fade has finished.", "The travel is short. A long travel with a fade looks like a wipe."],
     "quiz": [("In this entrance, which is shorter?", "The fade", ["The slide", "They are the same length", "It depends on the frame rate"],
               "A fade as long as the slide leaves the element half transparent while it moves, which looks weak."),
              ("Which curve suits the opacity keys of a short fade?", "Linear is fine", ["Strong ease-in", "An overshoot", "Hold keys"],
               "Over 3 to 6 frames nobody can see the curve of a fade. Spend the easing on the position.")]},
    {"id": "L03", "level": 1, "title": "Scale in", "kind": "move",
     "pick": {"styles": ["entrance: scale in", "entrance: scale in + fade"], "prop": "scale", "classes": OUT, "ms": [280, 800], "max_overshoot": 2.5},
     "idea": "The element grows from a smaller size to full size and settles, with no bounce. Used for cards, icons and pictures that should appear without travelling.",
     "watch": ["It grows from its own centre (the anchor point is in the middle).", "It does not start at 0 %: it starts part of the way, so the growth reads as a settle, not as an explosion.",
               "There is no overshoot. It only slows down."],
     "quiz": [("What decides the point an element grows from?", "Its anchor point", ["Its position", "The comp centre", "The layer order"],
               "Scale and rotation happen around the anchor point. Move it with the Pan Behind tool (Y)."),
              ("An entrance scales from 80 % to 100 %. Compared with 0 % to 100 % in the same time it looks...", "Calmer", ["Faster", "Bouncier", "The same"],
               "Less change in the same time is a lower speed.")]},
    {"id": "L04", "level": 1, "title": "Exit with ease-in", "kind": "move",
     "pick": {"style_starts": ["exit: slide", "exit: scale out"], "prop": None, "classes": IN, "ms": [160, 520]},
     "idea": "Leaving is the mirror of arriving: the element starts slowly and is at full speed when it goes. Exits are shorter than entrances, because nobody needs to read something that is leaving.",
     "watch": ["The first frames barely move.", "It is fastest on its last frame.", "It is shorter than the entrances in lessons 1 to 3."],
     "quiz": [("Which key carries the large influence in an ease-in exit?", "The first key, outgoing", ["The last key, incoming", "Both the same", "Neither: it is linear"],
               "A high outgoing influence on the first key holds the element back at the start."),
              ("In the library, which is usually shorter?", "The exit", ["The entrance", "They are equal", "Neither is ever measured"],
               "Median entrance 563 ms, median exit 484 ms in the analysed videos.")]},
    {"id": "L05", "level": 1, "title": "Move from A to B with ease in-out", "kind": "move",
     "pick": {"styles": [f"move / change: {s}" for s in SLIDES], "prop": "position", "classes": {"ease-in-out", "ease-in-out (fast start)"}, "ms": [400, 1200], "max_anticipation": 2.5, "max_overshoot": 2.5},
     "idea": "An element that is already on screen moves to a new place. It has to start from rest and end at rest, so it eases at both ends. The library's version is not symmetric: it leaves quickly and takes its time to arrive.",
     "watch": ["It is at rest before and after.", "The fastest moment comes before the middle of the move.", "The arrival is softer than the departure."],
     "quiz": [("Easy Ease (F9) gives 33 % influence on both keys. The library's ease in-out is closer to...", "About 50 % out and 55 to 90 % in", ["33 % out and 33 % in", "0 % out and 100 % in", "100 % out and 0 % in"],
               "The measured medians are (0.49, 0, 0.46, 1) and, for the fast-start kind, (0.48, 0, 0.11, 1)."),
              ("Why not use ease-out alone for a move between two resting places?", "It would jump from rest to full speed", ["It would overshoot", "It would take longer", "After Effects does not allow it"],
               "Ease-out starts at full speed. That is right for something entering, wrong for something that was standing still.")]},

    {"id": "L06", "level": 2, "title": "Overshoot pop", "kind": "move",
     "pick": {"style_starts": ["entrance: scale pop"], "prop": "scale", "classes": {"back/overshoot"}, "ms": [200, 1000], "min_overshoot": 4, "max_overshoot": 30, "min_area": 0.35, "min_swing": 3.0},
     "idea": "The element grows past its final size and comes back, once. It gives buttons, badges, icons and single words a little life. "
             "Pops measured with good confidence are rare in the library (most are too quick or too small to fit well), so this lesson rests on few examples.",
     "watch": ["It goes past 100 % once, then settles.", "It does not bounce a second time.", "The way back is slower than the way up."],
     "quiz": [("How large is a typical overshoot in the library?", "About 5 to 13 % past the end value", ["About 30 to 50 %", "Under 1 %", "Exactly 100 %"],
               "Median 6 % for moves of 400 ms and more, 13 % for the quick ones around 320 ms. This lesson's example swings further than most."),
              ("Two keys can overshoot when...", "The value graph's handle rises above the end value", ["Both keys are linear", "The keys are hold keys", "Position is not separated"],
               "On a one-dimensional property the curve between two keys may leave the range of the two values.")]},
    {"id": "L07", "level": 2, "title": "Long expo-out settle", "kind": "move",
     "pick": {"style_starts": ["entrance: slide", "entrance: scale in + slide"], "prop": "position", "classes": {"expo-out"}, "ms": [800, 1700]},
     "idea": "A long move that does almost all of its travel at once and then glides for a second. It lets a big element arrive fast and still feel heavy and calm.",
     "watch": ["After a quarter of the time it is nearly there.", "The glide at the end lasts longer than the fast part.", "Nothing else starts until the fast part is over."],
     "quiz": [("An expo-out move of 920 ms is half way after about...", "A tenth of the time", ["Half of the time", "Three quarters of the time", "The last frame"],
               "The library's 920 ms expo-out is (0.14, 0.88, 0.16, 0.98): half way at roughly 90 ms."),
              ("What makes an expo-out in After Effects?", "A short, fast outgoing ease and a very long incoming ease", ["Easy Ease on both keys", "Two linear keys", "A hold key at the start"],
               "Out about 14 % at high speed, in about 84 % at speed 0.")]},
    {"id": "L08", "level": 2, "title": "Slide and scale together", "kind": "move",
     "pick": {"styles": [f"entrance: scale in + {s}" for s in SLIDES], "prop": "position", "classes": OUT, "ms": [320, 1000], "need": ["scale"], "max_overshoot": 2.5},
     "idea": "The element rises and grows at the same time. Two properties, one move: it arrives from a little further away and a little smaller, and both settle together. "
             "It is the library's favourite way to bring in a card or a screen.",
     "watch": ["Position and scale start on the same frame.", "Both slow down together and stop together.", "The scale change is small. The travel does most of the work."],
     "quiz": [("Position and scale are animated together. Their keys should...", "Sit on the same frames and use the same kind of curve", ["Have very different lengths", "Use opposite curves", "Never overlap"],
               "When both follow one curve on the same frames the eye reads one move, not two."),
              ("A card enters from 85 % scale. Why not from 0 %?", "A small change reads as settling into place; from 0 % it reads as a pop", ["0 % cannot be keyed", "It would be slower", "It would change the colour"],
               "How far a property travels decides the character of the move as much as the curve does.")]},
    {"id": "L09", "level": 2, "title": "Travel on an arc", "kind": "move",
     "pick": {"style_starts": ["move / change: slide", "entrance: slide"], "prop": "position", "classes": None, "ms": [400, 1400], "arc": 8, "dirs": ["left", "right"]},
     "idea": "The element does not go straight from A to B: its path bows. Arcs make moves look thrown or carried instead of pushed along a rail.",
     "watch": ["Pause half way: the element is off the straight line between start and end.", "The speed along the path still eases.", "The bow is one smooth curve, with no corner."],
     "quiz": [("How do you bend a motion path in After Effects?", "Pull the handles of the path in the Composition panel", ["Add an ease to the keys", "Turn on motion blur", "Separate the dimensions"],
               "Position keys are spatial: each has path handles in the viewer. With separated dimensions there is no path to pull."),
              ("The element's path is an arc. What does the easing control?", "The speed along that path", ["The shape of the path", "The colour", "The layer order"],
               "Path and timing are separate: the handles in the viewer shape the path, the keyframe ease shapes the speed.")]},

    {"id": "L10", "level": 3, "title": "Staggered entrance", "kind": "stagger",
     "pick": {"style": "entrance"},
     "idea": "Several elements do the same entrance, each starting a few frames after the one before. The eye reads them as a group and is led along it.",
     "watch": ["Every element makes the same move with the same curve.", "The gap between starts is the same every time.", "The next one starts long before the one before has finished."],
     "quiz": [("In the library the usual gap between staggered starts is about...", "170 ms (4 frames at 25 fps)", ["20 ms", "1 second", "Half the length of the video"],
               "The median stagger gap over the analysed videos is 170 ms."),
              ("The gap is 4 frames and each move lasts 14. While element 3 starts, element 1 is...", "Still moving", ["Finished long ago", "Not started", "Hidden"],
               "Element 1 started 8 frames earlier and needs 14: the moves overlap, which is what makes a stagger flow.")]},
    {"id": "L11", "level": 3, "title": "Text wipe reveal", "kind": "text",
     "pick": {"reveal": "left to right", "style": "smooth"},
     "idea": "A line of text appears from one side to the other, as if uncovered. It follows reading direction, so the viewer reads along with the reveal.",
     "watch": ["The letters do not move. Only the edge of the reveal travels.", "The edge is sharp.", "The line is readable as soon as the edge has passed."],
     "quiz": [("In a wipe reveal, what is animated?", "A matte or mask over the text", ["The text's position", "The font size", "The tracking"],
               "The text stands still; the shape that makes it visible grows."),
              ("How long should a line stay after it is revealed?", "About 720 ms per word", ["One frame per word", "Exactly 2 seconds, always", "Until the music ends"],
               "The library's median reading time is 720 ms per word.")]},
    {"id": "L12", "level": 3, "title": "Word by word", "kind": "text",
     "pick": {"reveal": "left to right", "style": "steps"},
     "idea": "The line appears one word at a time. Each word can land on a beat or on the voice.",
     "watch": ["Words appear whole, not letter by letter.", "The gap between words is steady.", "Earlier words stay put when a new one arrives."],
     "quiz": [("What makes a text animator reveal whole words instead of letters?", "Range Selector > Advanced > Based On: Words", ["A larger font", "Motion blur", "A longer comp"],
               "The range selector can count characters, words or lines."),
              ("Word-by-word reveals are usually timed to...", "The voice or the beat", ["The frame rate", "The comp size", "Nothing"],
               "The point of revealing in steps is to land each step on something heard.")]},
    {"id": "L13", "level": 3, "title": "Number counter", "kind": "counter",
     "pick": {},
     "idea": "A number runs up to its value and slows down as it arrives. It turns a statistic into an event.",
     "watch": ["The digits change fast at first and slowly at the end.", "The width of the number does not jump around.", "It stops on a round, readable frame."],
     "quiz": [("How is a running number made in After Effects?", "A Slider Control drives the Source Text with an expression", ["One text key per value", "A hundred text layers", "It cannot be done"],
               "Key the slider from the start value to the end value; the expression rounds it and writes it."),
              ("Which curve suits a counter?", "Ease-out", ["Ease-in", "Linear", "Hold"],
               "Slowing down lets the viewer read the final number as it settles.")]},
    {"id": "L14", "level": 3, "title": "Circle avatar pop with glow", "kind": "move",
     "pick": {"slot": True, "prop": None, "min_area": 0.3},
     "idea": "A round photo pops in with a soft coloured glow behind it. This is how the library shows people: testimonials, team members, users.",
     "watch": ["The photo is masked to a circle; the face fills about half of it.", "The glow is a blurred copy of the circle in the brand colour, behind the photo.", "Photo and glow scale together."],
     "quiz": [("In a practice rebuild, what goes in the circle?", "A labelled placeholder", ["A photo from the reference video", "A stock face from the web", "The client's logo"],
               "Practice uses placeholders. Real projects use the user's own images, placed with the asset request."),
              ("Why should photo and glow share one parent?", "So they scale and move as one", ["So the glow renders faster", "So the photo is sharper", "It is required by After Effects"],
               "One scale animation on the parent keeps the two in step.")]},

    {"id": "L15", "level": 4, "title": "Camera push in", "kind": "camera",
     "pick": {"what": "push in"},
     "idea": "The whole scene grows slowly towards the viewer. It adds focus and keeps a still layout alive.",
     "watch": ["Everything scales together, around the point of interest.", "The amount is small.", "It eases, or it runs the whole length of the shot."],
     "quiz": [("How do you move a 2D scene as one in After Effects?", "Parent every layer to a null and animate the null", ["Animate each layer by hand", "Scale the comp in the render queue", "Use a hold key"],
               "The null is the camera: scale it to zoom, move it to pan."),
              ("Where should the null's anchor be for a push in?", "On the point the push is aimed at", ["Top-left corner", "Anywhere", "Outside the frame"],
               "A scale happens around the anchor point, so that point stays put on screen.")]},
    {"id": "L16", "level": 4, "title": "Camera travels to the next scene", "kind": "transition",
     "pick": {"link": "camera travels to the next scene"}, "tr": {"type": "push", "dir": "left"},
     "idea": "Instead of cutting, the camera moves from the old content to new content beside it. The two scenes become two places in one world.",
     "watch": ["Old and new content are on screen together during the move.", "Both move at the same speed, as one picture.", "The move eases in and out."],
     "quiz": [("Why does a camera move link two scenes?", "They are shown as parts of one space", ["It is shorter than a cut", "It changes the colours", "It needs no keyframes"],
               "The viewer sees how to get from one to the other."),
              ("In the library, what share of scene changes is linked by motion only?", "57 %", ["5 %", "12 %", "95 %"],
               "57 % motion only, 12 % carry content, 26 % weak only, 5 % none.")]},
    {"id": "L17", "level": 4, "title": "Whip pan", "kind": "transition",
     "pick": {"types": ["whip pan / motion-blur wipe", "whip-pan cut (motion carries across)"], "link": "motion carries across the cut"}, "tr": {"type": "whip", "dir": "left"},
     "idea": "The old scene leaves so fast that it blurs, and the new one arrives from the other side still moving. The cut sits in the fastest frame, where nobody can see it.",
     "watch": ["The old scene speeds up until the cut.", "The new scene is at full speed on its first frame and slows down.", "Both travel in the same direction."],
     "quiz": [("Where is the cut in a whip pan?", "At the fastest moment", ["Before the move starts", "After everything has settled", "There is no cut"],
               "Ease-in up to the cut, ease-out after it."),
              ("Which pair of curves makes a whip?", "Expo-in out of the old scene, expo-out into the new", ["Linear and linear", "Ease-out then ease-in", "Two hold keys"],
               "The speed has to be highest at the join.")]},
    {"id": "L18", "level": 4, "title": "Panel wipe", "kind": "transition",
     "pick": {"link": "panel wipes in"}, "tr": {"type": "grow", "panel": "left"}, "bg_b": "dark",
     "idea": "A flat panel in the next scene's colour slides over the frame and becomes the new background.",
     "watch": ["The panel has a straight edge and one colour.", "It covers the whole frame.", "The new content arrives on the panel, after or while it lands."],
     "quiz": [("What colour is the panel?", "The background colour of the next scene", ["Always black", "The colour of the old scene", "Transparent"],
               "It becomes the next background, so it has to be that colour."),
              ("When does the new content appear?", "On top of the panel, as it lands", ["Before the panel moves", "Under the panel", "Never"],
               "The panel is the new scene's floor.")]},
    {"id": "L19", "level": 4, "title": "Cut on motion", "kind": "transition",
     "pick": {"types": ["cut on motion (moving before and after)"], "link": "motion carries across the cut"}, "tr": {"type": "cut", "moving": "left"},
     "idea": "A plain cut, placed while the picture is moving, with the next scene moving the same way. The motion carries the eye over the cut.",
     "watch": ["The frames just before the cut are moving.", "The frames just after it are moving in the same direction.", "There is no effect at all on the cut itself."],
     "quiz": [("What makes a hard cut feel smooth here?", "Motion in the same direction on both sides", ["A dissolve", "A sound effect alone", "A longer shot"],
               "This is the most common link in the library: motion carries across 33 % of scene changes."),
              ("The old scene moves left at the cut. The new scene should...", "Also be moving left", ["Stand still", "Move right", "Fade in"],
               "A change of direction at the cut makes the eye stumble.")]},

    {"id": "L20", "level": 5, "title": "A shape grows into the next background", "kind": "transition",
     "pick": {"link": "shape grows into the next background"}, "tr": {"type": "grow"}, "bg_b": "brand",
     "idea": "A button, a dot or a card of the old scene grows until it fills the frame, and its colour is the next scene's background. The old scene is not left: it turns into the new one.",
     "watch": ["The shape that grows was already part of the old scene.", "Its colour does not change while it grows.", "The cut comes when the frame is one flat colour."],
     "quiz": [("Why does this link feel stronger than a push?", "Something of the old scene becomes the new scene", ["It is faster", "It uses more colours", "It needs a camera"],
               "It is a content link: the same element is in both scenes."),
              ("How common is it in the library?", "Rare: about 1 % of scene changes", ["Half of them", "Every scene change", "Never seen"],
               "It is used sparingly, at the moments that matter.")]},
    {"id": "L21", "level": 5, "title": "Match cut on position and size", "kind": "transition",
     "pick": {"link": "match on position and size"}, "tr": {"type": "match"},
     "idea": "The new scene starts with a shape exactly where a shape of the old scene was, at the same size. The eye stays on the same spot and accepts the new picture.",
     "watch": ["On the frames either side of the cut, one outline is in the same place.", "What is inside the outline changes.", "After the cut the shape moves on to its new job."],
     "quiz": [("What has to match in a match cut?", "Position and size of one shape", ["The colours of the whole frame", "The text", "The music"],
               "The outline is the bridge; its content is what changes."),
              ("How do you get the two shapes to line up exactly?", "Copy position and size from the old shape's last frame", ["By eye", "With motion blur", "With a dissolve"],
               "Read the numbers on the last frame of the old scene and type them into the first frame of the new one.")]},
    {"id": "L22", "level": 5, "title": "An element that stays", "kind": "transition",
     "pick": {"link": "element stays on screen"}, "tr": {"type": "carry"},
     "idea": "One element stays on screen while everything around it is replaced. It is the thread of the video: a logo mark, a cursor, a card, a character.",
     "watch": ["One element does not blink or jump at the scene change.", "Everything else is replaced.", "It sits above both scenes."],
     "quiz": [("Where does a carried element live in the After Effects project?", "On its own layer above the scenes, across the cut", ["Inside the first scene's precomp", "Inside the last scene's precomp", "In the render queue"],
               "Inside a scene's precomp it would be cut with that scene."),
              ("What share of the library's scene changes keep an element on screen?", "About 7 %", ["70 %", "0 %", "100 %"],
               "7 % by measurement; small elements that move are missed, so the real share is higher.")]},
    {"id": "L23", "level": 5, "title": "Zoom-through cut", "kind": "transition",
     "pick": {"types": ["zoom-through cut", "camera zoom to new content"]}, "tr": {"type": "zoom"},
     "idea": "The camera rushes into the old scene, and the new scene is revealed still rushing the same way, then settles. It reads as going deeper into something.",
     "watch": ["The old scene scales up faster and faster.", "The new scene starts scaled and settles.", "Both scale in the same direction."],
     "quiz": [("Which way does the new scene scale after a zoom-in cut?", "The same way: it also grows towards its rest size", ["The opposite way", "It does not scale", "It rotates instead"],
               "Like a whip pan, the direction has to carry across the cut."),
              ("Where is the cut?", "At the fastest frame of the zoom", ["When the zoom is over", "Before it starts", "There is none"],
               "Speed hides the join.")]},
]
BY_ID = {l["id"]: l for l in LESSONS}


# ---------------------------------------------------------------- small helpers
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def fr(ms, fps):
    return max(1, int(round(ms / 1000.0 * fps)))


def bez(b):
    b = [float(x) for x in b]
    return [round(clamp(b[0], 0.0, 1.0), 3), round(clamp(b[1], -1.5, 2.5), 3), round(clamp(b[2], 0.0, 1.0), 3), round(clamp(b[3], -1.5, 2.5), 3)]


def ae_of(b, delta, frames, fps):
    """After Effects numbers for one stretch: influence in %, speed in the property's own units per second."""
    avg = delta / (frames / fps) if frames else 0.0
    x1, y1, x2, y2 = b
    whole = lambda v: (round(v) if abs(v) >= 20 else round(v, 1)) + 0.0          # + 0.0 turns -0.0 into 0.0
    return {"out_influence": round(clamp(x1 * 100, 0.1, 100)), "out_speed": whole(y1 / max(x1, 1e-3) * avg),
            "in_influence": round(clamp((1 - x2) * 100, 0.1, 100)), "in_speed": whole((1 - y2) / max(1 - x2, 1e-3) * avg)}


def key(p, label, unit, at, dur, frm, to, b, fps):
    frm, to = round(frm), round(to)
    return {"p": p, "label": label, "unit": unit, "at": int(at), "dur": int(dur), "from": frm, "to": to, "bezier": b, "ae": ae_of(b, to - frm, dur, fps)}


# ---------------------------------------------------------------- plans: the numbers of a rebuild
def plan_move(T, fps, geom=None, arc=False):
    fps = int(round(fps)); fm = 1000.0 / fps; what = T["what"]
    box = T.get("box_pct") or [40, 40, 20, 20]; size = T.get("size_px") or [box[2] * 19.2, box[3] * 10.8]
    P = T["props"]
    w = clamp(size[0], 200, 820); h = clamp(size[1], 140, 520)
    round_ = "scale" in P and "position" not in P and 0.75 < w / h < 1.35
    if round_:
        w = h = clamp(min(w, h), 180, 420)
    cx = clamp((box[0] + box[2] / 2) * 19.2, 420, 1500); cy = clamp((box[1] + box[3] / 2) * 10.8, 300, 780)
    if geom:
        w, h, cx, cy, round_ = geom["w"], geom["h"], geom["x"], geom["y"], geom.get("round", False)
    t0 = min(p["start_ms"] for p in P.values())
    keys = []; notes = []
    for name, p in sorted(P.items(), key=lambda kv: kv[1]["start_ms"]):
        at = LEAD + int(round((p["start_ms"] - t0) / fm)); dur = max(2, fr(p["duration_ms"], fps)); b = bez(p["bezier"])
        swing = {"over": p.get("overshoot_pct") or 0, "ant": p.get("anticipation_pct") or 0}
        if name == "position":
            dist = clamp((p.get("distance_pct_w") or 10) * 19.2, 40, 760); vx, vy = DIRS.get(p.get("direction") or "up", (0, -1))
            if vx and vy:
                dist /= math.sqrt(2)
            for ax, v, c, lab in (("x", vx, cx, "X Position"), ("y", vy, cy, "Y Position")):
                if not v:
                    continue
                d = v * dist
                frm, to = (c, c + d) if what == "exit" else (c - d, c) if what == "entrance" else (c - d / 2, c + d / 2)
                keys.append(dict(key(ax, lab, "px", at, dur, frm, to, b, fps), **swing))
            if arc and p.get("path") == "arc" and bool(vx) != bool(vy):
                bend = clamp((p.get("path_bend_pct") or 12) / 100.0 * dist, 30, 260)
                keys.append({"p": "y" if vx else "x", "label": "Y Position" if vx else "X Position", "unit": "px", "at": at, "dur": dur, "bow": round(bend), "rest": cy if vx else cx})
        elif name == "scale":
            a, z = p.get("from") or 0.0, p.get("to") or 1.0
            if what == "exit":
                frm, to = 100.0, clamp(z / a * 100 if a else 0, 0, 300)
            elif what == "entrance":
                frm, to = clamp(a / z * 100 if z else 0, 0, 300), 100.0
            else:
                frm, to = 100.0, clamp(z / a * 100 if a else 100, 20, 300)
            if abs(to - frm) < 3:
                continue
            keys.append(dict(key("scale", "Scale", "%", at, dur, frm, to, b, fps), **swing))
        elif name == "opacity":
            if what == "move / change":
                continue
            frm, to = (100.0, 0.0) if what == "exit" else (0.0, 100.0)
            keys.append(key("opacity", "Opacity", "%", at, dur, frm, to, LINEAR, fps))
        elif name == "rotation":
            deg = clamp((p.get("from") or 0) - (p.get("to") or 0), -180, 180)
            if abs(deg) >= 2:
                keys.append(key("rot", "Rotation", "deg", at, dur, deg, 0.0, b, fps))
    if "opacity" not in P and T.get("fade_frames") and what != "move / change":
        frm, to = (100.0, 0.0) if what == "exit" else (0.0, 100.0)
        keys.append(key("opacity", "Opacity", "%", LEAD, max(2, T["fade_frames"]), frm, to, LINEAR, fps))
    end = max(k["at"] + k["dur"] for k in keys)
    hidden = any(k["p"] == "opacity" for k in keys) or any(k["p"] == "scale" and min(k["from"], k["to"]) <= 1 for k in keys)
    layer = {"id": "Card", "type": "ellipse" if round_ else "rect", "x": round(cx), "y": round(cy), "w": round(w), "h": round(h)}
    if (geom or {}).get("label") or what == "move / change":
        layer.update(type="text", label=(geom or {}).get("label") or "Move", size=(geom or {}).get("size", 150))
    return {"kind": "move", "what": what, "fps": fps, "frames": end + HOLD, "end": end, "layer": layer,
            "keys": keys, "trim": None if hidden or what == "move / change" else ("in" if what == "entrance" else "out")}


def plan_stagger(T, fps):
    fps = int(round(fps)); fm = 1000.0 / fps
    n = int(clamp(T["count"], 3, 5)); gap = max(1, int(round(T["gap_ms"] / fm)))
    order = T["order"] if T["order"] in ("left to right", "right to left", "top to bottom", "bottom to top") else "left to right"
    horiz = order in ("left to right", "right to left")
    if horiz:
        w, h = min(300, 1400 // n - 40), 380
        slots = [(W / 2 + (i - (n - 1) / 2) * (w + 80), 560) for i in range(n)]
    else:
        w, h = 760, min(150, 760 // n - 24)
        slots = [(W / 2, 540 + (i - (n - 1) / 2) * (h + 40)) for i in range(n)]
    if order in ("right to left", "bottom to top"):
        slots = slots[::-1]
    els = []
    names = ["One", "Two", "Three", "Four", "Five"]
    for i, (x, y) in enumerate(slots):
        m = plan_move(T["member"], fps, {"w": w, "h": h, "x": x, "y": y, "label": names[i], "size": 120})
        for k in m["keys"]:
            k["at"] += i * gap
        m["layer"]["id"] = f"Card {i + 1}"
        els.append(m)
    end = max(k["at"] + k["dur"] for m in els for k in m["keys"])
    return {"kind": "stagger", "what": T["what"], "fps": fps, "frames": end + HOLD, "end": end, "count": n, "gap": gap, "order": order, "elements": els}


def scene_a():
    """A placeholder layout with enough shapes for the camera estimate to hold on to."""
    L = [{"id": "Title bar", "type": "rect", "x": 560, "y": 200, "w": 640, "h": 72, "radius": 36, "fill": "ink"}]
    for i in range(3):
        L.append({"id": f"Card {i + 1}", "type": "rect", "x": 420 + i * 540, "y": 600, "w": 460, "h": 420, "radius": 32, "fill": "white", "stroke": "muted", "strokeWidth": 3})
        L.append({"id": f"Dot {i + 1}", "type": "ellipse", "x": 420 + i * 540, "y": 520, "w": 150, "h": 150, "fill": ["brand", "accent", "ink"][i]})
        L.append({"id": f"Line {i + 1}", "type": "rect", "x": 420 + i * 540, "y": 700, "w": 300, "h": 28, "radius": 14, "fill": "muted"})
    return L


def scene_b(dark=False):
    ink = "white" if dark else "ink"
    return [{"id": "Panel", "type": "rect", "x": 1260, "y": 540, "w": 860, "h": 700, "radius": 40, "fill": "white" if not dark else "brand"},
            {"id": "Heading", "type": "rect", "x": 430, "y": 400, "w": 520, "h": 80, "radius": 40, "fill": ink},
            {"id": "Sub 1", "type": "rect", "x": 390, "y": 520, "w": 440, "h": 30, "radius": 15, "fill": "muted"},
            {"id": "Sub 2", "type": "rect", "x": 350, "y": 580, "w": 360, "h": 30, "radius": 15, "fill": "muted"},
            {"id": "Button", "type": "rect", "x": 320, "y": 700, "w": 300, "h": 84, "radius": 42, "fill": "accent"}]


def plan_camera(T, fps):
    fps = int(round(fps))
    dur = max(4, fr(T["dur_ms"], fps)); b = bez(T["easing"]["bezier"]) if T.get("easing") else LINEAR
    zoom = clamp(T["zoom"], 0.5, 2.0) * 100
    return {"kind": "camera", "fps": fps, "frames": LEAD + dur + HOLD, "end": LEAD + dur, "at": LEAD, "dur": dur, "zoom": round(zoom, 1), "bezier": b,
            "pan_x": round(clamp(T.get("pan_x_pct") or 0, -30, 30) * 19.2), "pan_y": round(clamp(T.get("pan_y_pct") or 0, -30, 30) * 10.8),
            "ae": ae_of(b, zoom - 100, dur, fps)}


def plan_transition(T, fps, lesson):
    fps = int(round(fps)); tr = dict(lesson["tr"])
    dur = int(clamp(T["length"], 6, 44))
    if tr.get("panel") and (T.get("grow") or {}).get("from_edge") in ("left", "right", "top", "bottom"):
        tr["panel"] = T["grow"]["from_edge"]
    a = 50                                               # frames of the first scene before the change starts
    return {"kind": "transition", "fps": fps, "tr": tr, "dur": dur, "a": a, "b": 50, "frames": a + dur + 50, "bg_b": lesson.get("bg_b", "bg")}


WORDS = ["Every", "call", "answered", "on", "time", "today"]


def plan_text(T, fps):
    fps = int(round(fps))
    n = int(clamp(T.get("words") or 3, 2, 5)) if T["style"] and "steps" in T["style"] else int(clamp(T.get("words") or 3, 2, 4))
    return {"kind": "text", "fps": fps, "words": WORDS[:n], "size": 132, "at": LEAD, "dur": max(3, fr(T["reveal_ms"], fps)), "steps": bool(T["style"] and "steps" in T["style"]),
            "rtl": T["reveal"] == "right to left", "frames": LEAD + max(3, fr(T["reveal_ms"], fps)) + HOLD + 10}


def plan_counter(T, fps):
    fps = int(round(fps)); dur = max(6, fr(T["dur_ms"], fps)); b = bez(T["easing"]["bezier"]) if T.get("easing") else [0.16, 1, 0.3, 1]
    to = int(clamp(abs(T["to"]), 20, 9999)); frm = int(clamp(abs(T["from"]), 0, to - 10)) if abs(T["from"]) < abs(T["to"]) else 0
    return {"kind": "counter", "fps": fps, "from": frm, "to": to, "at": LEAD, "dur": dur, "bezier": b, "frames": LEAD + dur + HOLD + 10, "ae": ae_of(b, to - frm, dur, fps)}


def plan(lesson, T, fps):
    k = T["kind"]
    if k == "move":
        p = plan_move(T, fps, arc=bool(lesson["pick"].get("arc")))
        if lesson["pick"].get("slot"):
            p["layer"].update(type="ellipse", w=300, h=300); p["glow"] = True
        return p
    if k == "stagger":
        return plan_stagger(T, fps)
    if k == "camera":
        return plan_camera(T, fps)
    if k == "transition":
        return plan_transition(T, fps, lesson)
    if k == "text":
        return plan_text(T, fps)
    return plan_counter(T, fps)


# ---------------------------------------------------------------- the plan as a motion spec (worked answer, starter, and versions with a known error)
def _tween(k, err):
    dur = max(2, int(round(k["dur"] * err.get("dur", 1.0)))) if k["p"] != "opacity" else k["dur"]
    ease = err.get("ease") if (err.get("ease") and k["p"] != "opacity") else k["bezier"]
    if err.get("no_overshoot") and k["p"] != "opacity":
        ease = [k["bezier"][0], min(1.0, max(0.0, k["bezier"][1])), k["bezier"][2], 1.0]
    return {"p": k["p"], "from": k["from"], "to": k["to"], "at": k["at"], "dur": dur, "ease": ease}


def _move_layers(P, mode, err):
    L = dict(P["layer"], fill="brand")
    if L["type"] == "rect":
        L["radius"] = 28
    out = []
    lift = 0
    if L["type"] == "text":                              # a text's y is its baseline: sit the word around the planned centre
        lift = round(L["size"] * 0.36)
        L = {"id": L["id"], "type": "text", "font": "head", "size": L["size"], "fill": "ink", "align": "center", "x": L["x"], "y": L["y"] + lift, "text": L["label"]}
        P = dict(P, keys=[dict(k, **({"from": k["from"] + lift, "to": k["to"] + lift} if k["p"] == "y" and "bow" not in k else {}), **({"rest": k["rest"] + lift} if k["p"] == "y" and "bow" in k else {})) for k in P["keys"]])
    if P.get("glow"):
        out.append({"id": "Glow", "type": "ellipse", "x": L["x"], "y": L["y"], "w": L["w"] + 40, "h": L["h"] + 40, "fill": "accent", "blur": 60, "opacity": 55})
        L = dict(L, fill="muted", stroke="white", strokeWidth=8, id="Avatar")
    if mode == "solution":
        anim = []
        for k in P["keys"]:
            if "bow" in k:
                d = max(2, int(round(k["dur"] * err.get("dur", 1.0)))); half = d // 2
                if not err.get("no_arc"):
                    anim.append({"p": k["p"], "keys": [[k["at"], k["rest"]], [k["at"] + half, k["rest"] - k["bow"], "ease-out"], [k["at"] + d, k["rest"], "ease-in"]]})
            else:
                anim.append(_tween(k, err))
        L["anim"] = anim
        if P.get("trim") == "in":
            L["in"] = P["keys"][0]["at"] + 1
            if P.get("glow"):
                out[0]["in"] = L["in"]
        if P.get("trim") == "out":
            L["out"] = max(a["at"] + a["dur"] for a in anim if "dur" in a)
        if P.get("glow"):
            out[0]["anim"] = [dict(a) for a in anim if a["p"] == "scale"] + [{"p": "opacity", "from": 0, "to": 55, "at": P["keys"][0]["at"], "dur": 4, "ease": "linear"}]
    out.append(L)
    return out


def spec(lesson, P, mode="solution", err=None):
    """mode: 'solution' (the worked answer) or 'starter' (the same layers at rest, nothing animated).
    err: a known mistake for the accuracy test: {"dur": 1.5}, {"ease": "linear"}, {"no_overshoot": True}, {"gap": 2}, {"zoom": 0.5}, {"plain": True}."""
    err = err or {}; fps = P["fps"]; sol = mode == "solution"
    S = {"meta": {"name": f"{lesson['id']} {'answer' if sol else 'practice'}", "fps": fps, "size": [W, H], "bg": "bg", "comps": "shots", "ease_rule": "free", "motion_blur": False, "links": {"content_share": 0}},
         "palette": dict(PALETTE), "fonts": dict(FONTS), "eases": {}, "shots": []}
    shot = {"id": "S01", "name": "Practice", "dur": P["frames"], "bg": "bg", "sfx": False, "layers": []}
    k = P["kind"]
    if k == "move":
        shot["layers"] = _move_layers(P, mode, err)
    elif k == "stagger":
        g = err.get("gap", 1.0)
        for i, m in enumerate(P["elements"]):
            m2 = dict(m, keys=[dict(q, at=q["at"] - i * P["gap"] + int(round(i * P["gap"] * g))) for q in m["keys"]])
            shot["layers"] += _move_layers(m2, mode, err)
    elif k == "camera":
        shot["layers"] = scene_a()
        if sol:
            d = max(2, int(round(P["dur"] * err.get("dur", 1.0)))); z = 100 + (P["zoom"] - 100) * err.get("zoom", 1.0); e = err.get("ease") or P["bezier"]
            an = [{"p": "zoom", "from": 100, "to": round(z, 1), "at": P["at"], "dur": d, "ease": e}]
            if abs(P["pan_x"]) >= 20:
                an.append({"p": "x", "from": W / 2, "to": W / 2 - P["pan_x"], "at": P["at"], "dur": d, "ease": e})
            if abs(P["pan_y"]) >= 20:
                an.append({"p": "y", "from": H / 2, "to": H / 2 - P["pan_y"], "at": P["at"], "dur": d, "ease": e})
            shot["camera"] = {"anim": an}
    elif k == "text":
        txt = " ".join(P["words"]); x0 = 300
        if P["steps"]:
            wid = [len(w) * P["size"] * 0.56 + P["size"] * 0.3 for w in P["words"]]; x = x0
            gap = max(1, int(round(P["dur"] * err.get("dur", 1.0) / max(1, len(P["words"]) - 1))))
            order = list(range(len(P["words"])))[::-1] if P["rtl"] else list(range(len(P["words"])))
            for i, w in enumerate(P["words"]):
                L = {"id": f"Word {i + 1}", "type": "text", "font": "head", "size": P["size"], "fill": "ink", "align": "left", "x": round(x), "y": 590, "text": w}
                if sol:
                    L["in"] = P["at"] + order.index(i) * gap
                shot["layers"].append(L); x += wid[i]
        else:
            wpx = len(txt) * P["size"] * 0.56 + 80
            L = {"id": "Line", "type": "text", "font": "head", "size": P["size"], "fill": "ink", "align": "left", "x": x0, "y": 590, "text": txt}
            if sol:
                d = max(2, int(round(P["dur"] * err.get("dur", 1.0))))
                cx = x0 + wpx / 2 - 20
                M = {"id": "Reveal matte", "type": "rect", "x": cx, "y": 550, "w": round(wpx), "h": 240, "fill": "ink", "matteOnly": True, "origin": [wpx / 2 if P["rtl"] else -wpx / 2, 0],
                     "anim": [{"p": "sx", "from": 0, "to": 100, "at": P["at"], "dur": d, "ease": err.get("ease") or "linear"}]}
                L["matte"] = "Reveal matte"
                shot["layers"].append(M)
            shot["layers"].append(L)
    elif k == "counter":
        L = {"id": "Number", "type": "counter", "font": "head", "size": 220, "fill": "ink", "align": "center", "x": W / 2, "y": 620, "value": P["to"], "thousands": ""}
        if sol:
            L["value"] = P["from"]
            L["anim"] = [{"p": "value", "from": P["from"], "to": P["to"], "at": P["at"], "dur": max(2, int(round(P["dur"] * err.get("dur", 1.0)))), "ease": err.get("ease") or P["bezier"]}]
        shot["layers"].append(L)
    if k != "transition":
        S["shots"].append(shot)
        return S

    # ---- two scenes and the change between them
    tr = P["tr"]; d = max(4, int(round(P["dur"] * err.get("dur", 1.0)))); typ = tr["type"]; plain = (not sol) or err.get("plain")
    dark = P["bg_b"] != "bg"
    A = {"id": "S01", "name": "Old scene", "dur": P["a"] + d, "bg": "bg", "sfx": False, "layers": scene_a()}
    B = {"id": "S02", "name": "New scene", "dur": P["b"], "bg": P["bg_b"], "sfx": False, "layers": scene_b(dark)}
    none = {"type": "cut", "link": "none", "why": "practice: the change is not built yet"}
    if plain:
        A["dur"] = P["a"] + d // 2; B["dur"] = P["b"] + d - d // 2; A["out"] = none
    elif typ in ("push", "whip", "zoom"):
        A["out"] = {"type": typ, "dur": d}
        if typ != "zoom":
            A["out"]["dir"] = tr.get("dir", "left")
        if typ in ("push", "zoom"):                      # these take their frames from the start of the next shot
            A["dur"] = P["a"]; B["dur"] = P["b"] + d
    elif typ == "grow":
        if tr.get("panel"):
            e = tr["panel"]
            box = {"left": (-30, H / 2, 60, H), "right": (W + 30, H / 2, 60, H), "top": (W / 2, -30, W, 60), "bottom": (W / 2, H + 30, W, 60)}[e]
            A["layers"].append({"id": "Wipe panel", "type": "rect", "x": box[0], "y": box[1], "w": box[2], "h": box[3], "fill": P["bg_b"]})
            A["out"] = {"type": "grow", "from": "Wipe panel", "dur": d}
        else:
            A["layers"][2]["fill"] = P["bg_b"]            # the dot of the first card is the shape that grows
            A["out"] = {"type": "grow", "from": "Dot 1", "dur": d}
    elif typ == "cut":                                   # cut on motion: both scenes travel the same way through the cut
        v = -1 if tr.get("moving", "left") == "left" else 1; n = max(6, d // 2)
        A["dur"] = P["a"] + n; B["dur"] = P["b"] + d - n
        A["camera"] = {"anim": [{"p": "x", "from": W / 2, "to": W / 2 - v * 620, "at": P["a"], "dur": n, "ease": "expo-in"}]}
        B["camera"] = {"anim": [{"p": "x", "from": W / 2 + v * 620, "to": W / 2, "at": 0, "dur": d - n + 6, "ease": "expo-out"}]}
        A["out"] = {"type": "cut"}
    elif typ == "match":
        A["dur"] = P["a"]; B["dur"] = P["b"] + d
        A["out"] = {"type": "cut"}
        B["layers"] = [{"id": "Cover", "type": "rect", "x": W / 2, "y": H / 2, "w": W, "h": H, "fill": "bg", "cover": True, "anim": [{"p": "opacity", "from": 100, "to": 0, "at": 0, "dur": max(4, d // 2), "ease": "linear"}]}] + B["layers"]
        B["layers"][-1] = dict(B["layers"][-1], fill="ink", match_cut={"layer": "S01/Dot 2", "at": 0, "dur": d, "ease": "smooth"})
        for L in B["layers"][1:-1]:
            L["enter"] = {"style": "fade", "at": max(2, d // 3), "dur": 8}
    elif typ == "carry":
        A["dur"] = P["a"] + d // 2; B["dur"] = P["b"] + d - d // 2
        A["out"] = {"type": "cut"}
        A["layers"] = [L for L in A["layers"] if not L["id"].endswith(" 2")]
        B["layers"] = [L for L in B["layers"] if L["id"] != "Panel"]
        S["carry"] = [{"id": "Kept card", "type": "rect", "w": 460, "h": 420, "radius": 32, "fill": "brand", "pos": [W / 2, 600], "sfx": False},
                      {"id": "Kept dot", "type": "ellipse", "w": 150, "h": 150, "fill": "white", "pos": [W / 2, 520], "sfx": False},
                      {"id": "Kept line 1", "type": "rect", "w": 300, "h": 28, "radius": 14, "fill": "white", "pos": [W / 2, 680], "sfx": False},
                      {"id": "Kept line 2", "type": "rect", "w": 200, "h": 28, "radius": 14, "fill": "ink", "pos": [W / 2 - 50, 740], "sfx": False}]
        for L in B["layers"]:
            L["x"] = L["x"] - 60 if L["x"] < W / 2 else L["x"]
    S["shots"] = [A, B]
    return S


# ---------------------------------------------------------------- the plan as After Effects steps
def _vel(k, first=True):
    a = k["ae"]; u = "px/s" if k["unit"] == "px" else ("%/s" if k["unit"] == "%" else "deg/s")
    return (f"first key, Outgoing Velocity: Influence {a['out_influence']} %, Speed {a['out_speed']:g} {u}" if first
            else f"last key, Incoming Velocity: Influence {a['in_influence']} %, Speed {a['in_speed']:g} {u}")


def _key_steps(k, name):
    s = [f"Go to frame {k['at']}. Set **{k['label']}** to {k['from']:g} {k['unit']} and click its stopwatch. Go to frame {k['at'] + k['dur']} ({k['dur']} frames later) and set it to {k['to']:g} {k['unit']}."]
    if k["bezier"] == LINEAR:
        s[0] += " Leave these two keys linear."
    else:
        s.append(f"Select both {k['label']} keys and press Ctrl+Shift+K (Keyframe Velocity). Type: {_vel(k)}; {_vel(k, False)}. "
                 f"This is cubic-bezier({', '.join(f'{x:g}' for x in k['bezier'])}).")
        if k.get("over", 0) >= 3:
            s.append(f"The curve goes about {k['over']:.0f} % past the end value and comes back. A negative incoming speed (or a very high outgoing one) is what does it: open the graph editor (Shift+F3, Edit Value Graph) and check that the line rises above the end value once.")
        if k.get("ant", 0) >= 3 and k["bezier"][1] < -0.02:
            s.append("The curve dips below the start value first: that is the anticipation. In the value graph the line must go the wrong way for the first frames.")
    return s


def steps(lesson, P):
    fps = P["fps"]; k = P["kind"]; lid = lesson["id"]
    S = [f"Open the practice project (ask for it: \"start practice {lid}\"; it is made by `train.py start {lid}`), or make a comp yourself: 1920 x 1080, {fps} fps, {P['frames']} frames. "
         f"In the practice project, work in the comp **S01 Practice**. Keep the first {LEAD} frames still: the check needs to see the picture at rest before anything moves."]
    if k in ("move", "stagger"):
        els = [P] if k == "move" else P["elements"]
        L = els[0]["layer"]
        shape = "circle" if L["type"] == "ellipse" else "rounded rectangle"
        if k == "move":
            S.append((f"The placeholder is the word \"{L['label']}\", a text layer of {L['size']} px. It is the layer **{L['id']}**. (A word is used because a plain shape that slides a short way only changes at its edges, and the check then loses it.)" if L["type"] == "text" else
                      f"The placeholder is a {shape}, {L['w']} x {L['h']} px, resting at ({L['x']}, {L['y']}). It is the layer **{'Avatar' if P.get('glow') else L['id']}**.")
                     + (" Behind it sits **Glow**: a larger circle in the accent colour with a Gaussian Blur of 60 at 55 % opacity. Parent Glow to Avatar (pick whip) so one scale animation drives both." if P.get("glow") else ""))
        else:
            S.append(f"There are {P['count']} placeholders, the words \"One\" to \"{['One', 'Two', 'Three', 'Four', 'Five'][P['count'] - 1]}\" on the text layers **Card 1** to **Card {P['count']}**, in a row {P['order']}. Animate Card 1 first, then copy.")
        m = els[0]
        if any(q["p"] in ("x", "y") for q in m["keys"]):
            S.append(f"Select {L['id']}, press P, right-click Position and choose **Separate Dimensions**. X and Y are now two plain numbers with their own graphs.")
        for q in m["keys"]:
            if "bow" in q:
                S.append(f"The path bows by about {q['bow']} px. Either keep Position unseparated and pull the path handles in the Composition panel until the middle of the path sits {q['bow']} px off the straight line, "
                         f"or, with separated dimensions, add three {q['label']} keys: {q['rest']:g} at frame {q['at']}, {q['rest'] - q['bow']:g} at frame {q['at'] + q['dur'] // 2}, {q['rest']:g} at frame {q['at'] + q['dur']}.")
            else:
                S += _key_steps(q, L["id"])
        if m.get("trim") == "in":
            S.append(f"The element must not be visible before the move, and in the reference it is already moving when it is first seen: go to frame {m['keys'][0]['at'] + 1} (one frame after the first key) and press Alt+[ to start the layer there" + (" (Avatar and Glow)." if m.get("glow") else "."))
        if m.get("trim") == "out":
            S.append(f"The element must be gone after the move: go to frame {m['end']} and press Alt+] to end the layer there.")
        if k == "stagger":
            S.append(f"Copy the keys to the other cards: select the animated properties on Card 1, Ctrl+C, go to frame {LEAD}, select Card 2 to Card {P['count']}, Ctrl+V. "
                     f"Each card keeps its own resting place, so for Position paste only the eased axis and fix the values, or animate each card the same way.")
            S.append(f"Offset the starts by **{P['gap']} frames**: move Card 2's keys {P['gap']} frames later, Card 3's {2 * P['gap']} frames later, and so on "
                     f"(select a card's keys and press Alt+Right Arrow once per frame). Order: {P['order']}.")
    elif k == "camera":
        S.append("The scene is a title bar and three cards. All of them are parented to the null **CAM** (zoom) through **CAM pan** (position). Animate only these two nulls: they are the camera.")
        S.append(f"Select CAM, press S. Frame {P['at']}: Scale 100 %, click the stopwatch. Frame {P['at'] + P['dur']} ({P['dur']} frames later): Scale {P['zoom']:g} %.")
        if P["bezier"] != LINEAR:
            S.append(f"Select both keys, Ctrl+Shift+K: first key, Outgoing Velocity: Influence {P['ae']['out_influence']} %, Speed {P['ae']['out_speed']:g} %/s; "
                     f"last key, Incoming Velocity: Influence {P['ae']['in_influence']} %, Speed {P['ae']['in_speed']:g} %/s. This is cubic-bezier({', '.join(f'{x:g}' for x in P['bezier'])}).")
        if abs(P["pan_x"]) >= 20 or abs(P["pan_y"]) >= 20:
            S.append(f"The picture also travels {P['pan_x']:+d} px across and {P['pan_y']:+d} px down. On CAM pan, separate the dimensions and key X and Y over the same frames with the same ease.")
    elif k == "transition":
        tr = P["tr"]; d = P["dur"]; a = P["a"]; typ = tr["type"]
        S[0] = (f"Open the practice project (\"start practice {lid}\"). It has two scenes, **S01 Old scene** and **S02 New scene**, joined by a plain cut in the main comp, {P['frames']} frames at {fps} fps. "
                f"The change you build should take about **{d} frames**.")
        if typ == "push":
            S += [f"In the main comp, let the two scene layers overlap by {d} frames: S02 starts at frame {a}, S01 ends at frame {a + d}.",
                  f"Over those {d} frames move S01 from X 960 to X {960 - W} and S02 from X {960 + W} to X 960 (separate the dimensions first). Both get the same ease so they travel as one picture: Ctrl+Shift+K, Influence 76 % on both sides, Speed 0 (cubic-bezier 0.76, 0, 0.24, 1).",
                  "Check a middle frame: the right edge of the old scene and the left edge of the new one must touch, with no gap."]
        elif typ == "whip":
            h1 = d // 2
            S += [f"The cut stays where it is, at frame {a + d}. The old scene leaves over the {h1} frames before it, the new one arrives over the {d - h1} frames after it.",
                  f"In S01 Old scene, add a null (Layer > New > Null Object), parent every layer to it, separate its Position. Key X from 960 at frame {a + d - h1} to {960 - 1150} at frame {a + d}. Ctrl+Shift+K: first key Outgoing Influence 70 %, Speed 0; last key Incoming Influence 16 %, Speed 0 (expo-in: slow, then very fast).",
                  f"In S02 New scene, do the same with a null: X from {960 + 1150} at frame 0 to 960 at frame {d - h1}. First key Outgoing Influence 16 % at high speed (drag the handle up), last key Incoming Influence 70 %, Speed 0 (expo-out).",
                  "Turn on motion blur for the layers and the comps (the switch with the three circles). Step over the cut frame by frame: both sides must be moving left."]
        elif typ == "zoom":
            S += [f"In the main comp, let the scenes overlap by {d} frames from frame {a}.",
                  f"Scale S01 from 100 % at frame {a} to about 400 % at frame {a + d}, easing in (Outgoing Influence 70 %), and fade it out over the last third.",
                  f"Scale S02 from about 40 % at frame {a} to 100 % at frame {a + d}, easing out (Incoming Influence 70 %). Both scale up: the direction carries across."]
        elif typ == "grow" and tr.get("panel"):
            e = tr["panel"]; side = e in ("left", "right")
            S += [f"In S01 Old scene add a rectangle shape layer on top: {'60 x 1080' if side else '1920 x 60'} px, filled with the new scene's background colour, parked just outside the {e} edge.",
                  f"Over {d} frames ending on the cut (frames {a} to {a + d}) scale its {'width' if side else 'height'} until it covers the frame (Scale {'X' if side else 'Y'} about {3300 if side else 1900} %, anchor on its {e} edge), with a strong ease in-out.",
                  "On the cut the frame is one flat colour: the new scene's background. The new scene's layers then enter on it."]
        elif typ == "grow":
            S += ["In S01 Old scene, pick the shape that will grow: **Dot 1**. Give it the new scene's background colour and move it to the top of the layer stack.",
                  f"Over {d} frames ending on the cut (frames {a} to {a + d}) scale it up until it covers the whole frame: about 1500 % for a 150 px circle. Ease in-out, Influence 76 % on both keys.",
                  "On the cut the frame is one flat colour. The new scene starts on that colour, and its layers enter on it."]
        elif typ == "cut":
            n = max(6, d // 2)
            S += [f"In S01 Old scene, parent every layer to a null. Over the last {n} frames before the cut move the null 620 px to the left, easing in (Outgoing Influence 70 %): it is at full speed on the last frame.",
                  f"In S02 New scene, parent every layer to a null. It starts 620 px to the right of its rest position and arrives over the first {d - n + 6} frames, easing out (Incoming Influence 70 %).",
                  "No effect on the cut. Step over it: the last old frame and the first new frame both move left."]
        elif typ == "match":
            S += ["Go to the last frame of S01 Old scene and read the Position and size of **Dot 2** (150 x 150 px).",
                  "In S02 New scene, on its first frame, put **Button** exactly there: same centre, same width and height (Roundness 75 so it is a circle). It keeps its own colour: the outline matches, the inside is new.",
                  f"Over the next {d} frames animate Button to its own place and size (300 x 84 px at 320, 700) with a strong ease in-out (Influence 76 % on both keys).",
                  "Fade the rest of the new scene in under it over the first frames, so only the matched shape is there on the cut."]
        elif typ == "carry":
            S += ["The element that stays must not live inside a scene. In the main comp, add shape layers **above both scene layers**: a rounded rectangle 460 x 420 px at (960, 600) in the brand colour, with a white circle and two short bars on it. The marks matter: a plain flat card gives the check nothing to recognise.",
                  "Let it run across the cut without any key at the cut. It does not blink, move or change size there.",
                  "Remove the middle card from the old scene and leave room for the kept card in the new one, so it has a place in both layouts."]
    elif k == "text":
        txt = " ".join(P["words"])
        if P["steps"]:
            gap = max(1, round(P["dur"] / max(1, len(P["words"]) - 1)))
            S += [f"The line is \"{txt}\", {P['size']} px, dark on light. In the practice project each word is its own text layer.",
                  f"Start the first word at frame {P['at']} (go there, select the layer, Alt+[). Start each next word {gap} frames later. The whole reveal takes {P['dur']} frames.",
                  "With one text layer instead: Animate > Opacity, set Opacity to 0 %, open Range Selector 1 > Advanced, set Based On to Words and Smoothness to 0 %, then key Start from 0 % to 100 %."]
        else:
            S += [f"The line is \"{txt}\", {P['size']} px, dark on light, on the layer **Line**.",
                  f"Add a rectangle shape layer above it that covers the whole line, with its anchor point on its {'right' if P['rtl'] else 'left'} edge. Set Line's Track Matte to that rectangle (Alpha Matte).",
                  f"On the rectangle, unlink Scale and key Scale X from 0 % at frame {P['at']} to 100 % at frame {P['at'] + P['dur']} ({P['dur']} frames). Leave the keys linear."]
    elif k == "counter":
        S += [f"The layer **Number** is a text layer, 220 px, centred. Add Effect > Expression Controls > Slider Control to it.",
              "Alt-click the stopwatch of Source Text and type: `Math.round(effect(\"Slider Control\")(\"Slider\"))`",
              f"Key the slider: {P['from']} at frame {P['at']}, {P['to']} at frame {P['at'] + P['dur']} ({P['dur']} frames).",
              f"Select both keys, Ctrl+Shift+K: first key Outgoing Influence {P['ae']['out_influence']} %, Speed {P['ae']['out_speed']:g}/s; last key Incoming Influence {P['ae']['in_influence']} %, Speed {P['ae']['in_speed']:g}/s."]
    S.append(f"Play it (Space) next to the reference clip. Leave {HOLD} still frames at the end. Save with Ctrl+S, then ask: \"check my rebuild of {lid}\". "
             f"You can also render the comp to an mp4 yourself and give me the file.")
    return S
