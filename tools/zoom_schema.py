#!/usr/bin/env python3
"""Zoom Suite 6 database schema, rebuilt from the FoxPro source.

The original .DBF files are not in this repository. This file is the single
source of truth for what they looked like, inferred from how the .PRG code
reads and writes each table:

  * field names and types come straight from REPLACE / STORE / SUM / LOCATE;
  * widths are best guesses from input masks (PICT '9999') and from the
    STR(field, n) calls in the printed reports;
  * a "?" in a note marks a guess with no direct evidence in the code.

Commands
--------
  python3 tools/zoom_schema.py prg [OUTFILE]
      Write CREATE_DB.PRG (default: ./CREATE_DB.PRG). Run it inside FoxPro
      to create the tables, their index tags and the starting rows.

  python3 tools/zoom_schema.py dbf OUTDIR
      Create the .DBF files directly with the `dbf` package
      (pip install dbf). The files have no index tags: open FoxPro and run
      DO CREATE_DB WITH "OUTDIR", .T. to build them.

  python3 tools/zoom_schema.py inspect DIR
      Compare existing .DBF files (e.g. a recovered backup) against this
      schema and print the differences.

Existing tables are never overwritten by any command.
"""

import os
import sys

# Field spec: (name, type, width, decimals). Types: C char, N numeric,
# D date, L logical. FoxPro 2.x limits field names to 10 characters.
#
# Table: name, fields, tags [(tag, expression)], seed rows [dict], note.
# Tables live in the data folder, except zoom.cfg (see "folder").

T = []


def table(name, fields, tags=(), seed=(), note="", folder="data", ext="DBF"):
    T.append(dict(name=name, fields=[_f(s) for s in fields], tags=list(tags),
                  seed=list(seed), note=note, folder=folder, ext=ext))


def _f(spec):
    # "agn_code N4" / "price N7,2" / "orddt D" / "billed L"
    name, kind = spec.split()
    t = kind[0]
    if t in "DL":
        return (name, t, 8 if t == "D" else 1, 0)
    size = kind[1:]
    w, _, d = size.partition(",")
    return (name, t, int(w), int(d or 0))


# --- Masters --------------------------------------------------------------

table("agents",
      ["agn_code N4", "agn_name C30", "agn_add1 C40", "agn_add2 C40",
       "agn_city C20", "agn_tel C30"],
      tags=[("code", "agn_code"), ("name", "agn_name")],
      note="Agents (satellite shops). AGN_*.PRG")

table("abook",
      ["ab_name C30", "ab_add1 C40", "ab_add2 C40", "ab_city C20",
       "ab_tel C30"],
      tags=[("name", "ab_name")],
      note="Address book. AB_*.PRG")

table("catagory",
      ["cat_code N4", "cat_name C30"],
      tags=[("cat_code", "cat_code")],
      seed=[dict(cat_code=1, cat_name="GENERAL")],
      note="Customer categories (spelling as in the code). EXPORT.PRG "
           "prices the web list from category 1.")

table("webcat",
      ["cat_code N4", "cat_name C30"],
      tags=[("code", "cat_code")],
      note="OpenZoom web categories. ADCAT/EDCAT.PRG")

table("wrk_code",
      ["work_code N2", "code_name C30", "web_code N4"],
      tags=[("code", "work_code")],
      seed=[dict(work_code=10, code_name="DEVELOPING"),
            dict(work_code=20, code_name="PRINTING")],
      note="Work codes (services). web_code type is a guess (only exported "
           "to CSV). Codes 10 and 20 are the order-entry defaults; the "
           "names are placeholders.")

table("wrk_item",
      ["work_item N4", "item_name C30"],
      tags=[("code", "work_item")],
      seed=[dict(work_item=3536, item_name="35MM 36 EXPOSURE ROLL")],
      note="Items brought in for work. 3536 is the order-entry default; "
           "the name is a placeholder.")

table("paytype",
      ["pay_code N2", "pay_name C20", "creditcard L"],
      seed=[dict(pay_code=1, pay_name="CASH", creditcard=False),
            dict(pay_code=2, pay_name="CREDIT CARD", creditcard=True)],
      note="Payment types. creditcard=.T. asks for card details (CARDET).")

table("kexmem",
      ["mem_no N6", "mem_name C30", "doi D", "doe D"],
      tags=[("mem_no", "mem_no")],
      note="KEX loyalty members; doi/doe = issue/expiry dates. The "
           "maintenance screens are missing, so there may be more fields.")

# --- Pricing --------------------------------------------------------------

table("aprice",
      ["agn_code N4", "workcode N2", "price N7,2"],
      tags=[("wcode", "workcode"), ("acode", "agn_code")],
      note="Agent price book. APAYEDIT.PRG")

table("cprice",
      ["cat_code N4", "workcode N2", "price N7,2"],
      tags=[("wcode", "workcode"), ("ccode", "cat_code")],
      seed=[dict(cat_code=1, workcode=10, price=0),
            dict(cat_code=1, workcode=20, price=0)],
      note="Category price book. CPAYEDIT.PRG")

COND = ["work_code N2", "variable C8", "condition C2", "num_value N10,2",
        "dat_value D", "work_price N10,2"]

table("acond", ["agn_code N4"] + COND,
      tags=[("search", "STR(agn_code,4)+STR(work_code,2)")],
      note="Agent price rules. The pricing code LOCATEs the first rule and "
           "reads on while agent+work code match, so tag SEARCH must keep "
           "them together.")

table("ccond", ["cat_code N4"] + COND,
      tags=[("search", "STR(cat_code,4)+STR(work_code,2)")],
      note="Category price rules, as acond.")

# --- Orders ---------------------------------------------------------------

AGN_ORDER = ["agent_code N4", "order_num N8", "workorder N8", "work_item N4",
             "work_qty N4", "work1 N2", "work2 N2", "work3 N2", "qty1 N4",
             "qty2 N4", "qty3 N4", "orderdate D", "proddate D", "produced L",
             "billed L", "total N10,2"]

table("agnfile", AGN_ORDER,
      tags=[("worder", "workorder"), ("ordref", "order_num")],
      note="Agent orders. ARECIEPT/APROD/AEDIT.PRG")

table("agnhist", AGN_ORDER + ["billdate D"],
      note="Billed agent orders. Only billed/billdate are seen (DEL_AGN.PRG);"
           " the rest assumes it is agnfile plus a bill date.")

table("counter",
      ["ordref N8", "worder N10", "orddt D", "cust_name C30", "cat_code N4",
       "itemcode N4", "quantity N4",
       "work_code1 N2", "work_code2 N2", "work_code3 N2",
       "work_qty1 N4", "work_qty2 N4", "work_qty3 N4",
       "unit_prc1 N10,2", "unit_prc2 N10,2", "unit_prc3 N10,2",
       "advance N10,2", "deldate D", "prod_date D", "delon D",
       "produced L", "delivered L",
       "gamt N10,2", "amt_full N10,2", "amt_due N10,2", "amt_recd N10,2",
       "ntotal N10,2", "icamt N10,2", "tax_per N5,2", "tax_amt N10,2",
       "discount L", "disc_per N5,2", "kex_member L", "kex_number N6",
       "creditcase L", "remarks C30", "pay_code N2"],
      tags=[("worder", "worder"), ("ordref", "ordref"), ("delon", "delon")],
      note="Counter (walk-in) orders. CRECIEPT/CPROD/CDEL/CNT_MOD.PRG")

table("credit",
      ["worder N10", "ordref N8", "cust_name C30", "date D",
       "amt_paid N10,2", "order_date D"],
      note="Payments against orders delivered on credit. CCLEAR.PRG")

table("cardet",
      ["holder_nm C30", "card_no C20", "valid_dt D", "amt_total N10,2",
       "order_no N8", "pay_code N2", "card_name C20", "order_date D"],
      note="Card payment details. CDEL.PRG")

table("lam_ord",
      ["book_date D", "del_date D", "advance N10,2", "due N10,2",
       "delivered L"],
      note="Lamination orders. Only these fields are seen (CASHREP/DEL_LAM);"
           " the lamination screens are missing.")

# --- Stock and sales ------------------------------------------------------

table("stk_itm",
      ["item_code N4", "item_name C30", "balance N6", "unit_price N10,2",
       "counter L", "web_code N4"],
      tags=[("code", "item_code"), ("name", "item_name")],
      note="Stock items; counter=.T. sells at the counter. web_code type is "
           "a guess.")

table("stk_trns",
      ["item_code N4", "date D", "describe C20", "incoming N6",
       "outgoing N6", "balance N6"],
      note="Stock movements. incoming is a guess (stock-in screen missing).")

table("sales",
      ["item_code N4", "quantity N4", "sale_date D", "unit_price N10,2",
       "tax_per N5,2", "disc_per N5,2", "kex_member L", "mem_num N6",
       "remarks C20", "total_amt N10,2"],
      tags=[("date", "sale_date")],
      note="Counter sales. CNT_SALE.PRG")

table("vouchers",
      ["vou_date D", "paid_to C30", "on_act_of C30", "amount N10,2"],
      note="Cash expense vouchers. CREP_VOU.PRG")

table("cashrep",
      ["date D", "advance N10,2", "delivery N10,2", "expenses N10,2",
       "voucher N4", "sales N10,2", "lami N10,2", "credit N10,2",
       "money_500 N6", "money_100 N6", "money_50 N6", "money_20 N6",
       "money_10 N6", "money_05 N6", "money_02 N6", "money_01 N6",
       "money_coin N7,2"],
      tags=[("date", "date")],
      note="Daily cash report. The code writes MONEY_COINS (11 chars); "
           "FoxPro matches it to MONEY_COIN.")

# --- System ---------------------------------------------------------------

table("system",
      ["header1 C60", "header2 C60", "header3 C60", "header4 C60",
       "footer1 C60", "footer2 C60", "agn_number N8", "cnt_number N10",
       "kex_dis N5,2"],
      seed=[dict(header1="THE PHOTO MAKERS", header2="", header3="",
                 header4="", footer1="", footer2="", agn_number=0,
                 cnt_number=0, kex_dis=0)],
      note="Exactly one record: report headers, last work order numbers, "
           "KEX discount %.")

# files: one row per table so BACKUP.PRG copies it. BACKUP.PRG loops
# while rec_pntr != reccount(), so it never reaches the last row: the
# final row is a deliberate placeholder.
_files = [dict(file_name=f"{t['name'].upper()}.DBF", backup=True)
          for t in T]
_files.append(dict(file_name="FILES.DBF", backup=True))
_files.append(dict(file_name="(END)", backup=False))
table("files",
      ["file_name C12", "backup L", "last_back D"],
      seed=_files,
      note="Tables to back up. BACKUP.PRG skips the last row, so the last "
           "row is a placeholder.")

table("zoom",
      ["backuppath C40", "dobackup L", "cntr_taxp N5,2", "cntr_tax1 N5,2",
       "ic_p N5,2"],
      seed=[dict(backuppath="A:\\", dobackup=False, cntr_taxp=0,
                 cntr_tax1=0, ic_p=0)],
      folder="program", ext="CFG",
      note="ZOOM.CFG: a one-record table with a .CFG extension in the "
           "program folder. The missing main program probably reads more "
           "settings from it (data path, printer, mode).")


# --- FoxPro generator -----------------------------------------------------

def _fox_value(v):
    if isinstance(v, bool):
        return ".T." if v else ".F."
    if isinstance(v, str):
        return '"' + v + '"'
    return repr(v)


def _wrap(head, items, tail, indent="   "):
    """Join items with commas, continuing long lines with ';'."""
    lines, cur = [], head
    for i, item in enumerate(items):
        piece = item + ("," if i < len(items) - 1 else "")
        if len(cur) + len(piece) + 1 > 76:
            lines.append(cur + " ;")
            cur = indent + piece
        else:
            cur = cur + (" " if not cur.endswith("(") else "") + piece
    lines.append(cur + tail)
    return lines


def make_prg():
    out = []
    w = out.append
    w("* CREATE_DB.PRG - create the Zoom Suite 6 tables, index tags and")
    w("* starting rows. Generated by tools/zoom_schema.py: edit that file")
    w("* and regenerate rather than editing this one.")
    w("*")
    w("* Usage (from the program folder):")
    w('*   DO CREATE_DB                  && tables in .\\DATA')
    w('*   DO CREATE_DB WITH "D:\\ZOOM\\DATA"')
    w('*   DO CREATE_DB WITH "DATA", .T.  && only (re)build index tags')
    w("*")
    w("* A table that already exists is never overwritten: it is skipped,")
    w("* and only its index tags are rebuilt.")
    w("")
    w("PARAMETERS zdpath, zidxonly")
    w("SET TALK OFF")
    w("SET SAFETY OFF")
    w("SET EXCLUSIVE ON")
    w("CLOSE ALL")
    w('IF TYPE("zdpath")<>"C"')
    w('   zdpath="DATA"')
    w("ENDIF")
    w('IF TYPE("zidxonly")<>"L"')
    w("   zidxonly=.F.")
    w("ENDIF")
    w("zdpath=ALLTRIM(zdpath)")
    w('IF RIGHT(zdpath,1)="\\"')
    w("   zdpath=LEFT(zdpath,LEN(zdpath)-1)")
    w("ENDIF")
    w('IF .NOT. FILE(zdpath+"\\NUL")')
    w("   ? \"Creating folder \"+zdpath")
    w("   RUN MD &zdpath")
    w("ENDIF")
    w('zdpath=zdpath+"\\"')
    w("")
    for t in T:
        if t["folder"] == "program":
            w(f"* --- {t['name'].upper()}.{t['ext']}")
            w(f'ztbl="{t["name"].upper()}"')
            w(f'zfile="{t["name"].upper()}.{t["ext"]}"')
        else:
            w(f"* --- {t['name'].upper()}")
            w(f'ztbl=zdpath+"{t["name"].upper()}"')
            w('zfile=ztbl+".DBF"')
        for line in _wrap_note(t["note"]):
            w("* " + line)
        w("IF FILE(zfile)")
        w('   ? "Exists, not touched: "+zfile')
        w("ELSE")
        w("   IF zidxonly")
        w('      ? "Missing, no tags built: "+zfile')
        w("   ELSE")
        cols = [f"{n} {k}" if k in "DL" else
                (f"{n} {k}({wd},{d})" if k == "N" else f"{n} {k}({wd})")
                for n, k, wd, d in t["fields"]]
        for line in _wrap("      CREATE TABLE &ztbl (", cols, ")",
                          indent="         "):
            w(line)
        for row in t["seed"]:
            w("      APPEND BLANK")
            sets = [f"{k} WITH {_fox_value(v)}" for k, v in row.items()]
            for line in _wrap("      REPLACE", sets, "", indent="         "):
                w(line)
        w("      USE")
        if t["ext"] != "DBF":
            w(f'      RENAME {t["name"].upper()}.DBF TO {zfile_name(t)}')
        w('      ? "Created: "+zfile')
        w("   ENDIF")
        w("ENDIF")
        if t["tags"]:
            w("IF FILE(zfile)")
            w("   USE &zfile EXCLUSIVE")
            for tag, expr in t["tags"]:
                w(f"   INDEX ON {expr} TAG {tag}")
            w("   USE")
            w("ENDIF")
        w("")
    w("CLOSE ALL")
    w('? "Done."')
    w("RETURN")
    return "\r\n".join(out) + "\r\n"


def zfile_name(t):
    return f"{t['name'].upper()}.{t['ext']}"


def _wrap_note(text, width=72):
    words, lines, cur = text.split(), [], ""
    for word in words:
        if len(cur) + len(word) + 1 > width:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    if cur:
        lines.append(cur)
    return lines


# --- Python (dbf package) -------------------------------------------------

def _dbf():
    try:
        import dbf
    except ImportError:
        sys.exit("This command needs the dbf package: pip install dbf")
    return dbf


def make_dbfs(outdir):
    dbf = _dbf()
    os.makedirs(outdir, exist_ok=True)
    for t in T:
        final = os.path.join(outdir, zfile_name(t))
        if os.path.exists(final):
            print(f"Exists, not touched: {final}")
            continue
        path = os.path.join(outdir, t["name"].upper() + ".DBF")
        spec = "; ".join(f"{n} {k}" if k in "DL" else
                         (f"{n} N({wd},{d})" if k == "N" else
                          f"{n} C({wd})")
                         for n, k, wd, d in t["fields"])
        tbl = dbf.Table(path, spec, dbf_type="db3", codepage="cp437")
        tbl.open(dbf.READ_WRITE)
        for row in t["seed"]:
            tbl.append(row)
        tbl.close()
        if path != final:
            os.rename(path, final)
        print(f"Created: {final} ({len(t['seed'])} rows)")
    print("ZOOM.CFG belongs in the program folder, next to the .PRG files.")
    print("No index tags yet: in FoxPro run "
          f'DO CREATE_DB WITH "{outdir}", .T.')


def inspect(folder):
    dbf = _dbf()
    files = {f.upper(): f for f in os.listdir(folder)}
    for t in T:
        key = zfile_name(t)
        if key not in files:
            print(f"{key}: missing")
            continue
        tbl = dbf.Table(os.path.join(folder, files[key]))
        tbl.open(dbf.READ_ONLY)
        actual = {}
        for name in tbl.field_names:
            info = tbl.field_info(name)
            kind = chr(info.field_type) if isinstance(info.field_type, int) \
                else str(info.field_type)
            actual[name.lower()] = (kind[0], info.length, info.decimal)
        rows = len(tbl)
        tbl.close()
        expected = {n: (k, wd, d) for n, k, wd, d in t["fields"]}
        diffs = []
        for n, e in expected.items():
            a = actual.get(n)
            if a is None:
                diffs.append(f"  missing field {n} {_fmt(e)}")
            elif a != e:
                diffs.append(f"  {n}: schema {_fmt(e)}, file {_fmt(a)}")
        for n, a in actual.items():
            if n not in expected:
                diffs.append(f"  extra field {n} {_fmt(a)}")
        status = "matches" if not diffs else "differs"
        print(f"{key}: {rows} rows, {status}")
        for d in diffs:
            print(d)


def _fmt(f):
    k, w, d = f
    return k if k in "DL" else (f"{k}({w},{d})" if k == "N" else f"{k}({w})")


def main(argv):
    if len(argv) < 2 or argv[1] not in ("prg", "dbf", "inspect"):
        sys.exit(__doc__)
    cmd = argv[1]
    if cmd == "prg":
        target = argv[2] if len(argv) > 2 else "CREATE_DB.PRG"
        with open(target, "w", newline="", encoding="ascii") as fh:
            fh.write(make_prg())
        print(f"Wrote {target}")
    elif len(argv) < 3:
        sys.exit(__doc__)
    elif cmd == "dbf":
        make_dbfs(argv[2])
    else:
        inspect(argv[2])


if __name__ == "__main__":
    main(sys.argv)
