# TGC-Designer-Tools (2k25-friendly fork. It is compatible also for earlier versions 2k23, 2k21 and TGC2019)

* Added functionality select trees (tree tab in TGC-Designer-Tools)
* Windows exe is created with build.bat
* Custom tgc_definitions.py can be done with tgc_tree_selector With names.html (new build is required)


## OpenStreetMap data is processed locally

The tool no longer queries the OpenStreetMap Overpass servers. Download an OSM XML extract of your course area once (openstreetmap.org Export, or `osmium extract -b LEFT,BOTTOM,RIGHT,TOP region.osm.pbf -o course.osm`), then click **Select .OSM File** before importing. `.osm`, `.osm.gz` and `.osm.bz2` are supported; `.pbf` must be converted to XML first. The file is cropped to your lidar area on your machine.
