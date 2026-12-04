/**
 * The demo analysis, shaped exactly like the future `POST /analyze` response.
 *
 * Swapping this for the real backend is one call:
 *
 *   const response: AnalysisResponse = await fetch('/analyze', {...}).then(r => r.json());
 *
 * No component reads anything but `AnalysisResponse`, so nothing else changes.
 *
 * Scores are NOT written out by hand here — they are derived from
 * `rules.json` through the same pure scorer the backend mirrors. Edit a
 * penalty in the rules file and this demo follows.
 */

import rulesJson from '../domain/rules.json';
import { parseRuleSet } from '../domain/parse-rules';
import { scoreDrugs } from '../domain/scoring';
import type { AnalysisResponse, Mutation } from '../domain/types';

/**
 * Validated at load, not cast. A transcription mistake in `rules.json` throws
 * naming the offending path instead of rendering a wrong resistance level.
 */
export const ruleSet = parseRuleSet(rulesJson);

/**
 * Synthetic RT region, 240 codons, generated for the demo.
 *
 * Not a real patient sequence and not a published reference. Codon 181 is
 * `TGT` (Cys) and codon 184 is `GTG` (Val), so mutation calling finds Y181C
 * and M184V where the worked example says it should. Every other codon is
 * arbitrary but stop-free.
 */
const RT_NUCLEOTIDES =
  'GTATTTAGTACTGCATTCTCGAGTATACAAAGCCACATGCCAGGATCCTCACCCAGCAAC' +
  'TGGACGGGGGAGTACAGGGGGCCGGGAGGTATGCTTCAAGCACCGGTCGTGTATACTCGT' +
  'TGTACACGCGACGAACATTCAGCAGGCTCCCTACTTCTGGGTAAGAGTCGCTCCCTTGCC' +
  'GAGAAACTAAGCCATTCTACATCCTCCGTACTGCCCTGTAGATGTGGCAAATCTTGCCCA' +
  'TCAACATCGGGGCCAACATTAATAACGCAAGCGGGAATCCTGGGTGAAGAAATTATACGA' +
  'AGGAATCAGAACAGAAGTCATGTCAGCCCTAGCGTTACTCGAAGCGAATATCTACAGGCA' +
  'TTATGTCTACACGCACTATTCTGTGCTGAAATAACCGATGGAAGTAAACTGCGTGAGCCG' +
  'GGGAAGGATCGGCACTTATACAGAGGTCCGGAGCGCTTATACGAGGTGGGGACACGGCGT' +
  'CAAGATACATCAATTTTGCACCGTATATCCAACTATACCATGGCATTCTGTGATAGCAAC' +
  'TGTATGGCTGTGCCAAGACAAGGCGTGGAAGGAGACACGAACATTTTCAAAGAAAAATCG' +
  'GAGTCAATACGAGGTCCGCCACAGCGAGCACGTACACTAGCAACTGAATTTTGTTGCTCA' +
  'TTTCGCGACGCGGACGCGATGGAGTGTCGGAACGGATGTACGATATGCGAGACGTGTGTC';

/** 0-based index of a codon's first base, for an alignment starting at codon 1. */
const ntIndexOf = (codon: number) => (codon - 1) * 3;

const mutations: Mutation[] = [
  {
    id: 'Y181C',
    gene: 'RT',
    position: 181,
    refAa: 'Y',
    altAa: 'C',
    codon: RT_NUCLEOTIDES.slice(ntIndexOf(181), ntIndexOf(181) + 3),
    ntIndex: ntIndexOf(181),
  },
  {
    id: 'M184V',
    gene: 'RT',
    position: 184,
    refAa: 'M',
    altAa: 'V',
    codon: RT_NUCLEOTIDES.slice(ntIndexOf(184), ntIndexOf(184) + 3),
    ntIndex: ntIndexOf(184),
  },
];

export const demoResponse: AnalysisResponse = {
  schemaVersion: '1.0',

  sample: {
    id: 'patient_001',
    // The lab sequences protease together with the first ~240 RT codons, so
    // the submitted read is longer than the analysed region. 1023 nt in,
    // 720 nt of RT codons 1-240 out.
    lengthNt: 1023,
    region: 'RT',
    codonRange: [1, 240],
    ambiguousBases: 0,
    alignmentMode: 'semi-global',
    ambiguityPolicy: 'reject',
    synthetic: true,
  },

  ruleSet: {
    name: ruleSet.name,
    version: ruleSet.version,
    provenance: ruleSet.provenance,
  },

  sequence: {
    nucleotides: RT_NUCLEOTIDES,
    codonOffset: 1,
  },

  mutations,

  drugs: scoreDrugs(
    ruleSet,
    mutations.map((m) => m.id),
  ),

  unsupportedDrugs: ruleSet.unsupportedDrugs,

  warnings: [
    'Trimmed 303 nt upstream of RT codon 1 (protease region, not analysed).',
  ],
};
