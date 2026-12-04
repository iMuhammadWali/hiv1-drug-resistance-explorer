# The analysis pipeline: pure functions, one module per step, no I/O.
#
#   1. fasta      parse and validate FASTA text
#   2. translate  nucleotides -> amino acids in the best reading frame,
#                 each with its codon index; mixed bases kept as options
