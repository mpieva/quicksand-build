#! /usr/bin/env python3

from Bio import SeqIO
from Bio.Seq import UndefinedSequenceError
from pathlib import Path
import gzip
import sys


def parse_terms(arg):
    # comma-separated list of taxa or accession IDs, whitespace around the commas is ignored
    return {x.strip() for x in arg.split(",") if x.strip()}


def matches(terms, record):
    """
    True if any of the terms matches the record. A term matches if it is
    - a taxon in the lineage (e.g. 'Mammalia', 'Homo')
    - the organism itself (e.g. 'Homo sapiens')
    - a species of which the organism is a subspecies/variety/strain
      (e.g. 'Homo sapiens' matches "Homo sapiens subsp. 'Denisova'")
    - the accession ID, with or without version (e.g. 'NC_023100' or 'NC_023100.1')
    """
    organism = record.annotations["organism"]
    names = set(record.annotations["taxonomy"])
    names.add(organism)
    accession = record.annotations["accessions"][0]
    for term in terms:
        if term in names:
            return True
        if organism.startswith(term + " "):
            return True
        if term.split(".")[0] == accession:
            return True
    return False


# 'root' includes everything
include = "root" if sys.argv[1].strip() == "root" else parse_terms(sys.argv[1])
# 'None' excludes nothing
exclude = set() if sys.argv[2].strip() == "None" else parse_terms(sys.argv[2])

krakenuniq_map = open("krakenuniq.map", "w")

for arg in sys.argv[3:]:
    with gzip.open(arg, "rt") as gb:
        for seq_gb in SeqIO.parse(gb, "genbank"):
            # skip if _not_ included
            if include != "root" and not matches(include, seq_gb):
                continue
            # skip if excluded
            if matches(exclude, seq_gb):
                continue
            organism = seq_gb.annotations["organism"].replace(" ", "_").replace("/", "_")
            if any(
                x in organism for x in ["[", "(", "{"]
            ):  # [Candida], (In: Bacteria) --> unclear taxonomy, abort
                continue
            # extract the taxonomy-ID from the genebank entry
            taxid = [x for x in seq_gb.features[0].qualifiers["db_xref"] if x.startswith("taxon")][0].split(":")[1]
            acc = seq_gb.id
            
            filename = f"{taxid}__{acc}.fasta"
            try:
                with open(filename, "w") as fasta_out:
                    SeqIO.write(seq_gb, fasta_out, "fasta")
                # this is for kraken-uniq based database construction 
                print(
                    acc,
                    taxid,
                    organism,
                    sep="\t",
                    file=krakenuniq_map
                )

            except UndefinedSequenceError:
                # sometimes fresh releases contain sequences without the actual letters.
                Path(filename).unlink()  # delete the empty file
                print(f"No sequence contained in {acc}", file=sys.stderr)
                continue

krakenuniq_map.close()
