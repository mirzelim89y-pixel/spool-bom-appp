[app]

title = Spool BOM
package.name = spoolbom
package.domain = org.spoolbom

source.dir = .
source.include_exts = py,png,jpg,kv,atlas

version = 1.0

requirements = python3,kivy,pdfplumber,openpyxl

orientation = portrait
fullscreen = 0

android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE

android.api = 35
android.minapi = 23

[buildozer]

log_level = 2
warn_on_root = 1
