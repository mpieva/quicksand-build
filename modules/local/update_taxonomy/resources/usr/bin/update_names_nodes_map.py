#! /usr/bin/env pypy3

"""
Add the custom genomes (--genomes) to the NCBI taxonomy.

Every custom genome gets a new (fake) taxID, added as subspecies of the taxID given
in the map-file. Writes new_names.dmp, new_nodes.dmp and updated_map.map.

The map-file has 2 or 3 whitespace-separated columns and no header:
    <identifier>  <taxID>  [<name>]
Blank lines are ignored. The pipeline fails if the map-file contains malformed lines,
duplicated identifiers or taxIDs that are not part of the taxonomy.
"""

import sys, shutil


def fail(message):
    print(f"[update_taxonomy] ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def read_taxids(dmp_file):
    """
    given a names.dmp or nodes.dmp file, return the set of taxIDs (first column)
    """
    with open(dmp_file) as infile:
        return {int(line.split("\t|\t", 1)[0]) for line in infile if line.strip()}


def read_map(filemap):
    """
    parse the map-file, return a list of (identifier, taxID, name) tuples
    """
    entries = []
    errors = []
    with open(filemap) as infile:
        for n, line in enumerate(infile, start=1):
            fields = line.strip().split(None, 2)  # any whitespace, also handles \r\n
            if not fields:
                continue  # blank line
            if len(fields) < 2:
                errors.append(f"line {n}: expected '<identifier> <taxID> [<name>]', got '{line.strip()}'")
                continue
            acc, taxid = fields[0], fields[1]
            name = fields[2].strip() if len(fields) == 3 else acc
            if not taxid.isdigit():
                errors.append(f"line {n}: taxID '{taxid}' of '{acc}' is not a number")
                continue
            entries.append((acc, int(taxid), name))
    if errors:
        fail(f"malformed map-file {filemap}:\n  " + "\n  ".join(errors))
    return entries


def check_duplicates(entries):
    seen = set()
    duplicates = []
    for acc, _, _ in entries:
        if acc in seen and acc not in duplicates:
            duplicates.append(acc)
        seen.add(acc)
    if duplicates:
        fail(
            "the map-file contains duplicated identifiers (each genome needs a unique identifier):\n  "
            + "\n  ".join(duplicates)
        )


def check_taxids_exist(entries, known_taxids):
    missing = [(acc, taxid) for acc, taxid, _ in entries if taxid not in known_taxids]
    if missing:
        fail(
            "the following taxIDs from the map-file are not part of the taxonomy (nodes.dmp). "
            "They might be outdated or mistyped, please look them up at https://www.ncbi.nlm.nih.gov/taxonomy:\n  "
            + "\n  ".join(f"{acc}\t{taxid}" for acc, taxid in missing)
        )


def copy_and_append(infile_name, outfile_name, lines):
    """
    copy the dmp file and append the new lines. Make sure the appended lines dont
    end up in the last line of a (custom) file without a final newline
    """
    with open(infile_name) as infile, open(outfile_name, "w") as outfile:
        shutil.copyfileobj(infile, outfile)
    needs_newline = False
    with open(outfile_name, "rb") as f:
        if f.seek(0, 2) > 0:  # file not empty
            f.seek(-1, 2)
            needs_newline = f.read(1) != b"\n"
    with open(outfile_name, "a") as outfile:
        if needs_newline:
            outfile.write("\n")
        for line in lines:
            outfile.write(line)


if __name__ == "__main__":
    names_file = sys.argv[1]
    nodes_file = sys.argv[2]
    filemap = sys.argv[3]

    entries = read_map(filemap)
    check_duplicates(entries)

    node_taxids = read_taxids(nodes_file)
    check_taxids_exist(entries, node_taxids)

    # new taxIDs start above the highest existing one
    # (+10000 as buffer, to stay clear of taxIDs added in the near future)
    highest_taxid = max(node_taxids | read_taxids(names_file)) + 10000

    # (identifier, old taxID, new taxID, name)
    new_taxa = [
        (acc, taxid, highest_taxid + i, name)
        for i, (acc, taxid, name) in enumerate(entries, start=1)
    ]

    # first, create the new filemap
    with open("updated_map.map", "w") as outfile:
        for acc, _, new_taxid, name in new_taxa:
            print(acc, new_taxid, name, sep="\t", file=outfile)

    # now update the names.dmp file
    copy_and_append(
        names_file,
        "new_names.dmp",
        [
            "\t|\t".join([
                str(new_taxid),        # new taxid
                acc,                   # name
                f"{acc}_{new_taxid}",  # unique name
                "scientific name",     # name class, quicksand requires "scientific name"
            ]) + "\t|\n"               # NCBI line end
            for acc, _, new_taxid, _ in new_taxa
        ],
    )

    # now update the nodes.dmp file
    # krakenuniq only uses the first 3 columns, the others are filled in for completeness
    copy_and_append(
        nodes_file,
        "new_nodes.dmp",
        [
            "\t|\t".join([
                str(new_taxid),  # new taxid
                str(old_taxid),  # parent = the taxid from the map-file
                "subspecies",    # rank
                "",              # EMBL code, leave empty
                "8",             # division ID (8 = Unassigned), ignored because of the inherit flag
                "1",             # inherit the division from the parent
                "1",             # genetic code ID (1 = Standard), ignored because of the inherit flag
                "1",             # inherit the genetic code from the parent
                "2",             # mitochondrial genetic code ID (2 = Vertebrate Mitochondrial), ignored because of the inherit flag
                "1",             # inherit the mitochondrial genetic code from the parent
                "0",             # GenBank hidden flag: not hidden
                "0",             # not the root of a hidden subtree
                "Attention. This node created by the quicksand-build pipeline. The taxid is FAKE. Dont use this taxonomy outside the quicksand context",
            ]) + "\t|\n"         # NCBI line end
            for _, old_taxid, new_taxid, _ in new_taxa
        ],
    )
