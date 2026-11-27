process EXTRACT_FASTA{
    container "${ workflow.containerEngine == 'singularity' && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/biopython:1.84' :
        'quay.io/biocontainers/biopython:1.84' }"
    tag "Extract RefSeq"

    input:
        tuple val(include), val(exclude)
        path(genome)

    output:
        path("*.fasta"), emit: fasta
        path("*.map"), emit: krakenuniq_map

    script:
        // single-quote the lists for bash, so that taxa with spaces (e.g. "Homo sapiens") or
        // quotes (e.g. "Homo sapiens subsp. 'Denisova'") are passed as one argument each
        def quote = { "'" + it.toString().replace("'", "'\\''") + "'" }
        """
        extract_families.py ${quote(include)} ${quote(exclude)} ${genome}
        """
}