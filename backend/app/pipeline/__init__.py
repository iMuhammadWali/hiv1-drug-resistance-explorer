# The analysis pipeline: pure functions, one module per step, no I/O.
#
#   1. fasta      parse and validate FASTA text
#   2. translate  nucleotides -> amino acids in the best reading frame,
#                 each with its codon index; mixed bases kept as options
#   3. align      protein vs HXB2 PR+RT: semi-global DP, BLOSUM62, affine gaps;
#                 one column per RT position (blosum62.py holds the matrix)
#   4. qc         can the result be trusted: identity, frameshift, coverage, stops
#   5. mutations  every difference from HXB2: substitutions and mixtures,
#                 indels, and codons too ambiguous to call
#   6. score      HIVDB penalties per drug (rules from app/rules.py), and levels;
#                 substitutions, mixtures and indels are scored, ambiguous codons not
#   7. analyze    all of the above, returned as the AnalysisResponse dict
