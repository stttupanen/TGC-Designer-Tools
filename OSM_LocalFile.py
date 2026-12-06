#
#   Local OpenStreetMap data source.  OSM data is NEVER requested from the web (Overpass) any more.
#   The user selects an OSM XML extract (.osm, .osm.gz, .osm.bz2); it is cropped to the lidar area on this
#   machine and returned as an overpy.Result, so the rest of the tool works unchanged.
#
import bz2
import gzip
import os
import tkinter as tk
import xml.etree.ElementTree as ET

import overpy

_osm_local_override_filename = None  # type: tk.StringVar
_osm_local_override_errmsg = None    # type: tk.StringVar
_osm_local_err_frame = None          # type: tk.Frame
_selected_path = None
_cache = {}  # (path, mtime, bbox) -> overpy.Result

NO_FILE_TEXT = "File selected: <none>"


def get_selected_file():
    """Path of the selected local OSM file, or None."""
    return _selected_path


def set_selected_file(path):
    global _selected_path
    _selected_path = path if path else None
    _cache.clear()
    if _osm_local_override_filename is not None:
        _osm_local_override_filename.set(path if path else NO_FILE_TEXT)


def _open(path):
    lower = path.lower()
    if lower.endswith(".gz"):
        return gzip.open(path, "rb")
    if lower.endswith(".bz2"):
        return bz2.open(path, "rb")
    if lower.endswith(".pbf"):
        raise ValueError("OSM .pbf files are not supported directly.  Convert to XML first, e.g.: "
                         "osmium extract -b LEFT,BOTTOM,RIGHT,TOP in.osm.pbf -o course.osm")
    return open(path, "rb")


def _in_bbox(lat, lon, bbox):
    s, w, n, e = bbox
    return s <= lat <= n and w <= lon <= e


def _crop_to_xml(path, bbox, printf):
    """Streaming parse of the file.  Returns OSM XML bytes for the bbox.
    Every way/relation touching the bbox is kept complete (all member nodes/ways), so geometry is never
    truncated and nothing ever needs to be fetched from a server."""
    coords = {}     # node id -> (lat, lon)
    node_tags = {}  # node id -> tags (tagged nodes only)
    ways = {}       # way id -> (node refs, tags)
    rels = {}       # relation id -> (members, tags)

    printf("Reading local OpenStreetMap file " + str(path))
    with _open(path) as f:
        for _, el in ET.iterparse(f, events=("end",)):
            tag = el.tag
            if tag == "node":
                nid = int(el.get("id"))
                coords[nid] = (float(el.get("lat")), float(el.get("lon")))
                tags = {t.get("k"): t.get("v") for t in el.findall("tag")}
                if tags:
                    node_tags[nid] = tags
                el.clear()
            elif tag == "way":
                ways[int(el.get("id"))] = ([int(n.get("ref")) for n in el.findall("nd")],
                                           {t.get("k"): t.get("v") for t in el.findall("tag")})
                el.clear()
            elif tag == "relation":
                rels[int(el.get("id"))] = ([(m.get("type"), int(m.get("ref")), m.get("role", "")) for m in el.findall("member")],
                                           {t.get("k"): t.get("v") for t in el.findall("tag")})
                el.clear()

    keep_ways = set()
    for wid, (nds, _) in ways.items():
        for nid in nds:
            c = coords.get(nid)
            if c is not None and _in_bbox(c[0], c[1], bbox):
                keep_ways.add(wid)
                break

    keep_rels = set()
    for rid, (mem, _) in rels.items():
        for mtype, ref, _role in mem:
            if (mtype == "way" and ref in keep_ways) or \
               (mtype == "node" and ref in coords and _in_bbox(coords[ref][0], coords[ref][1], bbox)):
                keep_rels.add(rid)
                break
    for rid in keep_rels:
        for mtype, ref, _role in rels[rid][0]:
            if mtype == "way" and ref in ways:
                keep_ways.add(ref)

    keep_nodes = {nid for nid, (la, lo) in coords.items() if _in_bbox(la, lo, bbox)}
    for wid in keep_ways:
        keep_nodes.update(n for n in ways[wid][0] if n in coords)

    printf("Local OSM: %d nodes, %d ways, %d relations in area" % (len(keep_nodes), len(keep_ways), len(keep_rels)))

    root = ET.Element("osm", version="0.6")

    def add_tags(el, tags):
        for k, v in tags.items():
            ET.SubElement(el, "tag", k=k, v=v)

    for nid in keep_nodes:
        la, lo = coords[nid]
        add_tags(ET.SubElement(root, "node", id=str(nid), lat=repr(la), lon=repr(lo)), node_tags.get(nid, {}))
    for wid in keep_ways:
        el = ET.SubElement(root, "way", id=str(wid))
        for n in ways[wid][0]:
            if n in coords:
                ET.SubElement(el, "nd", ref=str(n))
        add_tags(el, ways[wid][1])
    for rid in keep_rels:
        el = ET.SubElement(root, "relation", id=str(rid))
        for mtype, ref, role in rels[rid][0]:
            # Drop members that aren't present so overpy never tries to resolve them remotely
            if (mtype == "way" and ref in keep_ways) or (mtype == "node" and ref in keep_nodes):
                ET.SubElement(el, "member", type=mtype, ref=str(ref), role=role)
        add_tags(el, rels[rid][1])
    return ET.tostring(root, encoding="utf-8")


def get_local_osm_data(bottom_lat, left_lon, top_lat, right_lon, printf=print):
    """Argument order matches the old getOSMData: South, West, North, East.
    Returns an overpy.Result, or None if no file is selected or it can't be read."""
    path = _selected_path
    if not path:
        printf("No local OpenStreetMap file selected.  Use 'Select .OSM File' first (OSM data is processed locally, nothing is downloaded).")
        return None
    if not os.path.isfile(path):
        printf("Local OpenStreetMap file not found: " + str(path))
        return None

    bbox = (min(bottom_lat, top_lat), min(left_lon, right_lon), max(bottom_lat, top_lat), max(left_lon, right_lon))
    key = (path, os.path.getmtime(path), bbox)
    if key in _cache:
        return _cache[key]
    try:
        xml_bytes = _crop_to_xml(path, bbox, printf)
        result = overpy.Overpass().parse_xml(xml_bytes)  # parser only; no request is made
    except Exception as e:
        printf("Failed to read local OpenStreetMap file: %s: %s" % (type(e).__name__, e))
        return None
    _cache[key] = result
    return result


def add_local_override_ui(parent_frame, bg="grey25", fg="grey90", check_button_bg="grey60", check_button_fg="black"):
    """Adds the 'Select .OSM File' button and the selected-file label.  Called after the course button in tgc_gui.py."""
    global _osm_local_override_filename, _osm_local_override_errmsg, _osm_local_err_frame

    if _osm_local_override_filename is None:
        _osm_local_override_filename = tk.StringVar(value=_selected_path if _selected_path else NO_FILE_TEXT)
    if _osm_local_override_errmsg is None:
        _osm_local_override_errmsg = tk.StringVar(value="")

    frame = tk.Frame(parent_frame, bg=bg)
    top_frame = tk.Frame(frame, bg=bg)
    bottom_frame = tk.Frame(frame, bg=bg)
    if _osm_local_err_frame is None:
        _osm_local_err_frame = tk.Frame(bottom_frame, bg=bg)

    fp_button = tk.Button(top_frame, text="Select .OSM File", command=on_filepick)
    info = tk.Label(top_frame, text="OSM is processed locally (no Overpass download)", bg=bg, fg=fg)
    filename_label = tk.Label(bottom_frame, textvariable=_osm_local_override_filename, wraplength=500, justify="left", bg=bg, fg=fg)
    err_label = tk.Label(_osm_local_err_frame, textvariable=_osm_local_override_errmsg, justify="left", fg="red", bg="black", wraplength=500)
    ok_err_button = tk.Button(_osm_local_err_frame, text=" OK ", fg="white", bg="red", cursor="hand2", command=lambda: show_error(""))

    frame.pack(pady=5)
    top_frame.pack(side="top")
    bottom_frame.pack(side="bottom")
    fp_button.pack(padx=10, pady=5, side="left")
    info.pack(padx=10, pady=5, side="right")
    filename_label.pack(side="top")
    err_label.pack(side="left")
    ok_err_button.pack(side="right")


def show_error(msg):
    if _osm_local_override_errmsg is None:
        return
    if not msg:
        _osm_local_override_errmsg.set("")
        if _osm_local_err_frame is not None:
            _osm_local_err_frame.pack_forget()
    else:
        _osm_local_override_errmsg.set(msg)
        if _osm_local_err_frame is not None:
            _osm_local_err_frame.pack(side="top")


def on_filepick():
    from tkinter import filedialog
    file = filedialog.askopenfilename(title="Select OSM File",
                                      filetypes=[("OSM XML (.osm, .osm.gz, .osm.bz2)", "*.osm *.gz *.bz2"), ("All Files", "*.*")])
    if not file:
        return
    # Quick validation that this is parseable OSM XML before accepting it
    try:
        with _open(file) as f:
            for _, el in ET.iterparse(f, events=("start",)):
                if el.tag != "osm":
                    raise ValueError("root element is <%s>, expected <osm>" % el.tag)
                break
        set_selected_file(file)
        show_error("")
    except Exception as e:
        show_error("Could not read the selected file as OSM XML: %s" % e)
