process DOWNLOAD_NCBI{
    publishDir "${params.outdir}/ncbi", mode: 'copy'
    tag "Download RefSeq"

    output:
        path('*.gz'), emit: gbff

    script:
        // NCBI no longer serves rsync; use HTTPS instead
        def base = "https://ftp.ncbi.nlm.nih.gov/refseq/release/mitochondrion"
        """
        curl -fsSL ${base}/ \\
            | grep -o 'href="[^"]*\\.genomic\\.gbff\\.gz"' \\
            | sed -e 's/^href="//' -e 's/"\$//' \\
            | sort -u \\
            | while read -r f; do
                curl -fSL --retry 3 -o "\$f" "${base}/\$f"
              done
        """
}
