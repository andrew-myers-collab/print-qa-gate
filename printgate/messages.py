"""Fixed plain-language text for each check ID: (severity, title, meaning, action)."""

MESSAGES = {
    "MESH001": ("error", "The file cannot be read.",
                "The file is empty, damaged, or not a 3D print file. There is nothing to check.",
                "Download or export the file again. Then run the check again."),
    "MESH002": ("error", "The surface has holes.",
                "Some edges of the surface do not join to anything. The printer software may print a broken part.",
                "Ask the designer for a fixed file. You can also fix it in a free model repair tool."),
    "MESH003": ("error", "Some surfaces meet in a bad way.",
                "Three or more surfaces share one edge. The inside and outside of the part are not clear.",
                "Ask the designer for a fixed file. You can also fix it in a free model repair tool."),
    "MESH004": ("error", "Some surfaces face the wrong way.",
                "Some surfaces point in while the surfaces next to them point out. The print can have gaps.",
                "Fix the file in a model repair tool so that all surfaces face outward."),
    "MESH005": ("warning", "Some surfaces have no area.",
                "The file has flat pieces with no size. Most printer software ignores them.",
                "Usually no action is needed. Fix the file if the print shows defects."),
    "MESH006": ("error", "The part is inside out.",
                "All surfaces point inward. Some printer software prints nothing or fills the wrong space.",
                "Flip the surfaces in a model repair tool, or ask the designer for a new export."),
    "SIZE001": ("error", "The part is too large for this device type.",
                "One side is longer than the profile allows. The device may be too bulky to use.",
                "Make sure you picked the right profile. Ask the designer for a smaller version."),
    "SIZE002": ("error", "The part is too small for this device type.",
                "One side is shorter than the profile allows. The part may be too small or too weak.",
                "Make sure you picked the right profile and units. Ask the designer for the correct size."),
    "SIZE003": ("error", "The part does not fit on the print bed.",
                "The part is larger than the printer in every flat position.",
                "Use a larger printer, or ask the designer for a file split into smaller parts."),
    "UNIT001": ("warning", "The file may be in inches.",
                "The part is very small, but it fits the profile when each inch becomes 25.4 millimeters.",
                "Scale the part by 25.4 in the printer software. Then check it again."),
    "WALL001": ("error", "Walls are too thin.",
                "Some walls are thinner than this device type needs. Thin walls can break or fail to print.",
                "Ask the designer for thicker walls. Do not print this file as it is."),
    "WALL002": ("warning", "Some walls are close to the lower limit.",
                "The walls pass, but some are only a little thicker than the minimum.",
                "Print with solid walls and full fill. Look for cracks after printing."),
    "SHELL001": ("warning", "The file has more separate pieces than expected.",
                 "The file holds pieces that do not touch. This device type should have fewer pieces.",
                 "Make sure each piece is meant to be there. Remove extra pieces before printing."),
    "PRO001": ("usage", "A profile is missing a value.",
               "The profile file does not give every value that the check needs.",
               "Add the missing value to the profile file."),
    "PRO002": ("usage", "A profile value has the wrong form.",
               "A value is text where a number must be, or a number is out of range.",
               "Correct the value in the profile file."),
    "PRO003": ("usage", "A profile minimum size is larger than its maximum.",
               "No part can meet both size limits.",
               "Make each minimum size equal to or smaller than the maximum size."),
    "PRO004": ("usage", "A profile warning wall is below its minimum wall.",
               "The warning limit must be equal to or larger than the error limit.",
               "Set the warning wall value equal to or larger than the minimum wall value."),
}

# Checks that run only when a profile sets their optional field.
OPTIONAL_MESSAGES = {
    "OVER001": ("warning", "Parts of the model hang in the air.",
                "Some surfaces point down with nothing under them. The print can sag or fail there.",
                "Print with supports, or ask the designer for a version that needs fewer."),
}


def finding(check_id, data):
    severity, title, meaning, action = (MESSAGES.get(check_id) or OPTIONAL_MESSAGES[check_id])
    return {"id": check_id, "severity": severity, "title": title,
            "meaning": meaning, "action": action, "data": data}
