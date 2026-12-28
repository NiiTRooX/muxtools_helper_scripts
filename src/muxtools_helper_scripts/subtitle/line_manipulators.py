# functions meant to be used with manipulate_lines()
import re
from collections.abc import Callable
from datetime import timedelta
from fractions import Fraction

from ass_tag_analyzer import AssValidTagItalic, ass_item_to_text, parse_line
from muxtools import TimeScale, TimeType, resolve_timesource_and_scale
from muxtools.subtitle.basesub import _Line
from muxtools.subtitle.sub import LINES
from muxtools.utils.types import TimeScaleT, TimeSourceT
from muxtools.utils.convert import timedelta_to_frame

__all__ = ["change_style_for_actor", "fix_missing_glyphs", "remove_credits", "replace_font_for_glyphs", "replace_full_width_chars", "replace_style", "replace_substr", "strip_weird_unicode", "swap_italic_tags", "trim_subs", "unfuck_bd_dx"]


def _replace_style_with_tag(line:_Line, style:str, tag:str, exact:bool, default_style:str="Default") -> None:
    """
    Prepends a formatting tag to the text of a line when its style matches the given style criteria, then resets the line's style to a default value.
    
    Args:
        line (_Line): The line object containing text and style attributes to modify.
        style (str): The style name or substring to match against the line's style.
        tag (str): The tag to prepend to the line's text when a match occurs.
        exact (bool): Whether the style match must be exact (True) or partial (False).
        default_style (str, optional): The style to assign after tagging. Defaults to "Default".
    
    Returns:
        None: The function modifies the `line` object in place.
    """
    if tag[0] != '\\':
        tag = '\\' + tag
    if (exact and style.casefold() == line.style.casefold()) or (not exact and style.casefold() in line.style.casefold()):
        if r"\an" not in line.text:
            line.text = f"{{{tag}}}{line.text}"
        line.style = default_style


def unfuck_bd_dx(lines:LINES) -> LINES:
    """
    Changes the styles of BD DX, BD Top DX, etc. to Default and Signs and adds the needed tags.
    
    Make sure the styles "Default" and "Signs" exist.
    
    Subs that use this style can be already fucked up (sometimes CR converts them to use Default style without adding an tags, sometimes script_res is 360p, sometimes 1080p and pos values don't have to match the resolution).
    """
    default_style = "Default"
    signs_style = "Signs"
    an1_style = "Bottom Left"
    an2_style = "BD DX"  # Default
    an3_style = "Bottom Right"
    an4_style = "Center Left"
    an5_style = "BD Center"  # has to be exact, or compare last
    an6_style = "Center Right"
    an7_style = "Top Left"
    an8_style = "Top DX"
    an9_style = "Top Right"
    sign_actor = "On-screen"
    for line in lines:
        _replace_style_with_tag(line, style=an1_style, tag=r"\an1", exact=False)
        replace_style(an2_style, default_style)([line])
        _replace_style_with_tag(line, style=an3_style, tag=r"\an3", exact=False)
        _replace_style_with_tag(line, style=an4_style, tag=r"\an4", exact=False)
        _replace_style_with_tag(line, style=an5_style, tag=r"\an5", exact=True)
        _replace_style_with_tag(line, style=an6_style, tag=r"\an6", exact=False)
        _replace_style_with_tag(line, style=an7_style, tag=r"\an7", exact=False)
        _replace_style_with_tag(line, style=an8_style, tag=r"\an8", exact=False)
        _replace_style_with_tag(line, style=an9_style, tag=r"\an9", exact=False)
        if sign_actor.casefold() in line.name.casefold():
            if (line.style.casefold() in [style.casefold() for style in ["Default", default_style, an2_style]]):
                if r"\an" not in line.text.casefold():
                    tags = r"\an2"
                    line.text = f"{{{tags}}}{line.text}"
                line.style = signs_style
    return lines


def remove_credits(lines:LINES) -> LINES:
    # Careful with stuff that could delete dialogue
    credits = [
            'Übersetzung:',
            'Spotting:',
            'Revision:',
            'Typesetting:',
            'Qualitätskontrolle:',
            'Projektleitung:',
            'Adaption:',
            "ToonsHub",
            "KawaSubs",
            "Subtitle Timing",
            "Editing & Typesetting",  # some English subtitle credits will be missed if they are in seperate lines
            "Translation:",
            "Translation Check:",
            "Crunchyroll:",
        ]
    removed_lines = []
    for line in lines:
        if any(credit in line.text for credit in credits):
            removed_lines.append(line)
    # removing lines inside the above loop skips the next iteration
    for line in removed_lines:
        lines.remove(line)
    return lines


def strip_weird_unicode(lines: LINES) -> LINES:
    """Remove or replace problematic Unicode characters, modifying lines in place."""
    _UNICODE_CLEANUP_TABLE = str.maketrans({
        # Invisible characters to remove
        "\u200b": None,  # zero width space
        "\u200e": None,  # left-to-right mark
        "\u202a": None,  # left-to-right embedding
        "\u202d": None,  # left-to-right override
        "\ufeff": None,  # byte order mark / zero width no-break space

        # Variation selectors. These shouldn't be stripped if the font supports them;
        # CR uses them with fonts that don't.
        "\ufe0e": None,  # text presentation
        "\ufe0f": None,  # emoji presentation

        # Replacements
        "\u2011": "-",       # non-breaking hyphen
        "\u3000": r"\h\h\h", # ideographic space; needs fact check (tested on Times New Roman Bold)
    })
    for line in lines:
        line.text = line.text.translate(_UNICODE_CLEANUP_TABLE)
    return lines


def replace_full_width_chars(lines: LINES) -> LINES:
    # Full-width ASCII -> regular ASCII
    table = {code: code - 0xFEE0 for code in range(0xFF01, 0xFF5F)}

    # These would become ASS override syntax, so leave them full-width
    for char in "＼｛｝":
        del table[ord(char)]

    for line in lines:
        line.text = line.text.translate(table)
    return lines


# def replace_font_for_glyphs(glyphs:list[str]|str, replacement_font:str, styles:list[str]|None=None) -> Callable[[LINES], LINES]:
#     r"""
#     Replaces the font of glyphs.
#     After the glyph the font is set back to the last \fn tag or style default if it's not present.
    
#     Returns a function usable with .manipulate_lines().
    
#     Args:
#         glyphs (list[str]): The glyphs that need a different font.
#         replacement_font (str): The font that includes the glyph(s).
#         style (list[str] | None): Only replace fonts of a specific style. Set to None to ignore styles.
#     """
#     if isinstance(glyphs, str):
#         glyphs = list(glyphs)
#     fn_pattern = re.compile(r'\\fn([^\\}]+)(?=[\\}])')  # this is supposed to find \fnFont that ends with '\' or '}'. Include this? ')'
#     def _replace_font_for_glyph(lines:LINES) -> LINES:
#         for line in lines:
#             for glyph in glyphs:
#                 if glyph in line.text:
#                     if not styles or (line.style.casefold() in [style.casefold() for style in styles]):
#                         replaced_text = ""
#                         end_text = ""
#                         prev_find = 0
#                         for glyph_match in re.finditer(glyph, line.text):
#                             pos = glyph_match.start()
#                             before = line.text[:pos]
#                             fn_matches = fn_pattern.findall(before)
#                             last_fn = fn_matches[-1] if fn_matches else ""
#                             replaced_text += line.text[prev_find:pos] + fr"{{\fn{replacement_font}}}{glyph}{{\fn{last_fn}}}"
#                             end_text = line.text[pos+1:]
#                             prev_find = pos + 1
#                         line.text = replaced_text + end_text
#                         # line.text = line.text.replace(glyph, fr"{{\fn{replacement_font}}}{glyph}{{\fn}}")
#         return lines
#     return _replace_font_for_glyph


def replace_font_for_glyphs(
    glyphs: list[str] | str,
    replacement_font: str,
    styles: list[str] | None = None,
) -> Callable[[LINES], LINES]:
    r"""
    Replaces the font of glyphs.
    After each run of glyphs, the font is set back to the last \fn tag,
    or to the style default if there is none or \r came after it.

    Returns a function usable with .manipulate_lines().

    Args:
        glyphs: The glyphs that need a different font.
        replacement_font: The font that includes the glyph(s).
        styles: Only replace fonts in these styles. None or empty means all styles.
    """
    # Longest first, so multi-codepoint glyphs win over their prefixes
    alternatives = "|".join(map(re.escape, sorted(filter(None, glyphs), key=len, reverse=True)))
    # Group 1: override blocks and escapes (never altered). Group 2: a run of glyphs.
    token_pattern = re.compile(rf"(\{{[^}}]*\}}|\\[Nnh])|((?:{alternatives})+)")
    font_tag_pattern = re.compile(r"\\(?:fn([^\\}]*)|r[^\\}]*)")
    wanted_styles = {style.casefold() for style in styles or []}

    def _replace_in_text(text: str) -> str:
        current_font = ""  # empty \fn restores the style default

        def _handle_token(match: re.Match) -> str:
            nonlocal current_font
            skipped, run = match.groups()
            if run:
                return f"{{\\fn{replacement_font}}}{run}{{\\fn{current_font}}}"
            for tag in font_tag_pattern.finditer(skipped):
                current_font = tag.group(1) or ""
            return skipped

        return token_pattern.sub(_handle_token, text)

    def _replace_font_for_glyphs(lines: LINES) -> LINES:
        if not alternatives:
            return lines
        for line in lines:
            if not wanted_styles or line.style.casefold() in wanted_styles:
                line.text = _replace_in_text(line.text)
        return lines

    return _replace_font_for_glyphs


def fix_missing_glyphs(lines:LINES) -> LINES:
    r"""
    Replaces the used font for glyphs that most fonts don't include.
    
    This replaces stuff regardless of style and whether it is commented or not.
    """
    glyphs = [('♪', "Arial"),
              ('・', "Arial Unicode MS"),
              ('）', "Yu Gothic"),  # replace with normal brackets?
              ('（', "Yu Gothic"), # 5mb font, who cares
              ('α', "Arial"),
              ('☆', "Segoe UI Symbol"),
              ('❤', "Segoe UI Symbol"),
              ('「', "Yu Gothic UI Semibold"),
              ('」', "Yu Gothic UI Semibold"),
              ('♥', "Segoe UI Symbol"), #❤︎
              ('♡', "Segoe UI Symbol"),
              ('Ⅱ', "Arial Unicode MS"),
              ('→', "Segoe UI Symbol"),
              ('←', "Segoe UI Symbol"),
              ('❗️', "Segoe UI Emoji"),
              ('❓️', "Segoe UI Emoji"),
              ('✋️', "Segoe UI Emoji"),
              ('⛳️', "Segoe UI Emoji"),
              ('♨️', "Segoe UI Emoji"),
              ]  # add glyphs here
    for glyph, font in glyphs:
        lines = replace_font_for_glyphs(glyphs=glyph, replacement_font=font)(lines)
    return lines


def replace_substr(old:str, new:str, styles:list[str] | str | None=None) -> Callable[[LINES], LINES]:
    """
    Replaces every occurence of a string with another.
    
    Returns a function usable with .manipulate_lines().
    """
    if isinstance(styles, str):
        styles = [styles]
    
    def _replace_substr(lines:LINES) -> LINES:
        for line in lines:
            if not styles or (line.style.casefold() in styles):
                line.text = line.text.replace(old, new)
        return lines
    return _replace_substr


def replace_style(old:str, new:str) -> Callable[[LINES], LINES]:
    """
    Replaces a every occurence of a style with another.
    
    Returns a function usable with .manipulate_lines().
    """
    def _replace_style(lines:LINES) -> LINES:
        for line in lines:
            if line.style.casefold() == old.casefold():
                line.style = new
        return lines
    return _replace_style


def change_style_for_actor(actor:str|list[str], old_style:str|list[str]|None, new_style:str) -> Callable[[LINES], LINES]:
    """
    Changes the style for a specific actor name e.g. sign.
    
    Returns a function usable with .manipulate_lines().
    
    Args:
        actor (str | list[str]): The actor name(s). Caseinsensitive.
        old_style (str | list[str] | None): The old style(s) to match. Set to None to ignore.
        new_style (str): The style name used as the replacement.
    """
    if isinstance(old_style, str):
        old_style = [old_style]
    if isinstance(actor, str):
        actor = [actor]
    def _change_style_for_actor(lines:LINES) -> LINES:
        for line in lines:
            style_match = line.style.casefold() in [style.casefold() for style in old_style]
            actor_match = line.name.casefold() in [actr.casefold() for actr in actor]
            if actor_match and (not old_style or style_match):
                line.style = new_style
        return lines
    return _change_style_for_actor


def trim_subs(
    lower_bound: int | None = None,
    upper_bound: int | None = None,
    timesource: TimeSourceT = Fraction(24000, 1001),
    timescale: TimeScaleT = TimeScale.MKV,
) -> Callable[[LINES], LINES]:
    """
    Trim subtitles to a frame range.
    Removes lines entirely outside the bounds and clamps lines that extend past them.

    Args:
        lower_bound: First frame to keep, or None for no lower limit.
        upper_bound: Last frame to keep, or None for no upper limit.

    Returns a function usable with .manipulate_lines().
    """
    if lower_bound is not None and upper_bound is not None and lower_bound > upper_bound:
        raise ValueError(f"lower_bound ({lower_bound}) is greater than upper_bound ({upper_bound})")

    resolved_ts = resolve_timesource_and_scale(timesource, timescale, caller=trim_subs)

    def to_delta(frame: int | None, time_type: TimeType) -> timedelta | None:
        if frame is None:
            return None
        return timedelta(milliseconds=resolved_ts.frame_to_time(frame, time_type, 2, True) * 10)

    start = to_delta(lower_bound, TimeType.START)
    end = to_delta(upper_bound, TimeType.END)

    def _trim_subs(lines: LINES) -> LINES:
        kept = []
        for line in lines:
            if start is not None:
                if line.end <= start:
                    continue
                line.start = max(line.start, start)
            if end is not None:
                if line.start >= end:
                    continue
                line.end = min(line.end, end)
            kept.append(line)

        lines[:] = kept
        return lines

    return _trim_subs


def swap_italic_tags(styles:str|list[str]|None=None, actors:str|list[str]|None=None) -> Callable[[LINES], LINES]:
    r"""
    Swaps \i1 and \i0.  
    Returns a function usable with .manipulate_lines().
    
    Args:
        styles (str | list[str] | None): Only work on lines that match the style name(s). Caseinsensitive. Set to None to ignore.
        actors (str | list[str] | None): Only work on lines that match the actor name(s). Caseinsensitive. Set to None to ignore.
    """
    styles = [styles] if isinstance(styles, str) else styles
    actors = [actors] if isinstance(actors, str) else actors
        
    def _swap_italic_tags(lines:LINES) -> LINES:
        for line in lines:
            if styles and line.style.casefold() not in styles:
                continue
            if actors and line.name.casefold() not in actors:
                continue
            items = parse_line(line.text)
            for item in items:
                if isinstance(item, AssValidTagItalic):
                    item.enabled = not item.enabled
            line.text = ass_item_to_text(items)
        return lines
    return _swap_italic_tags
