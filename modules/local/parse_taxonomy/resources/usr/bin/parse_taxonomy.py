#! /usr/bin/env pypy3

import sys
import json

def get_names_dict(names_file):
    names_dict = {}

    with open(names_file) as f:
        for line in f:
            if 'scientific name' in line:
                taxid,name,_ = line.strip().split("\t|\t", 2)
                names_dict[int(taxid)]=name
    return names_dict

def get_nodes_dict(taxonomy_file):
    taxonomy_dict = {}

    # Read the taxonomy file and create a dictionary of taxonomic IDs and their parent and ranks
    with open(taxonomy_file) as f:
        for line in f:
            fields = line.strip().split('\t|\t')
            taxid = int(fields[0])
            parent = int(fields[1].strip())
            rank = fields[2].strip()

            # create or update entry
            if taxid in taxonomy_dict:
                taxonomy_dict[taxid].update({'rank':rank, 'parent':parent})
            else:
                taxonomy_dict[taxid] = {'rank': rank, 'parent': parent, 'children': []}

            # add the children link
            if parent in taxonomy_dict:
                taxonomy_dict[parent]['children'].append(taxid)
            else:
                taxonomy_dict[parent] = {'children':[taxid]}
    return taxonomy_dict

def traverse_tree(taxid, nodes):
    """
    return the list of taxids from the leaf to the root, and whether the lineage is complete.
    Stops at the root, at a taxid that is not (fully) defined in nodes.dmp, or at a cycle.
    """
    results = []
    current = taxid
    while True:
        record = nodes.get(current)
        if record is None or "parent" not in record:
            # the taxid is only referenced as a parent but not defined in nodes.dmp
            # (or for the leaf: the NCBI gbff dbxref[taxon] tag doesnt match the NCBI taxonomy, it happens!)
            return results, False
        results.append(current)
        parent = record["parent"]
        if parent == current:  # root (1 is its own parent)
            return results, True
        if parent in results:  # cycle, broken taxonomy
            return results, False
        current = parent


if __name__ == '__main__':
    nodefile = sys.argv[1]
    namesfile = sys.argv[2]
    mapfile = sys.argv[3]

    taxids = [int(x.replace("\n","").split("\t")[1]) for x in open(mapfile,"r")]

    names = get_names_dict(namesfile)
    nodes = get_nodes_dict(nodefile)

    final_json = {}
    for taxid in taxids:
        taxonomy, complete = traverse_tree(taxid, nodes)

        # taxid not in the taxonomy. Reported downstream (FilesWithWrongTaxonomy.tsv)
        if taxonomy == []:
            continue
        # same, if the taxid itself has no scientific name
        if taxid not in names:
            print(f"[parse_taxonomy] WARNING: no scientific name for taxID {taxid}, skipping it", file=sys.stderr)
            continue

        if not complete:
            print(f"[parse_taxonomy] WARNING: incomplete lineage for taxID {taxid}: {taxonomy}", file=sys.stderr)
        unnamed = [x for x in taxonomy if x not in names]
        if unnamed:
            print(f"[parse_taxonomy] WARNING: no scientific name for taxIDs {unnamed} (lineage of taxID {taxid}), skipping them", file=sys.stderr)

        tmp = {
            nodes[x]['rank'] : names[x].replace(' ','_').replace('/','_')
            for x in taxonomy if x in names
        }
        # {taxid:{ 'species':'Homo_sapiens', 'family':'Hominidae' }}
        if len(tmp)>0:
            final_json[taxid] = tmp
    json.dump(final_json, sys.stdout)
