import {useEffect, useState} from 'react';
import {flushSync} from 'react-dom';

import {modelScoresById} from '../api/model';
import {
  contributionText,
  formatFold,
  LEVEL_FLAG,
  LEVEL_TEXT,
  reportContent,
  SCORE_RANGES,
} from '../domain/report';
import type {AnalysisResponse} from '../domain/types';

import './lab-report.css';

const formatDate = (d: Date) =>
  d.toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric'});

/** CSS string literal: quotes and backslashes escaped. */
const cssString = (s: string) => `"${s.replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"`;

/** Today's date, refreshed just before the browser prints. */
function usePrintDate(): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const refresh = () => flushSync(() => setNow(new Date()));
    window.addEventListener('beforeprint', refresh);
    return () => window.removeEventListener('beforeprint', refresh);
  }, []);
  return now;
}

/**
 * The printed report ("Download PDF report"). Hidden on screen; in print it
 * replaces the interactive page (see lab-report.css). Black and grey only, so
 * it reads the same on any printer. Every value comes from the response.
 */
export function LabReport({data}: {data: AnalysisResponse}) {
  const date = formatDate(usePrintDate());
  const {sample, ruleSet, drugs} = data;
  const model = modelScoresById(data);
  const {changes, qcDetail, notes} = reportContent(data);
  const hivdb = `HIVdb ${ruleSet.version}`;
  const hasFtc = drugs.some(d => d.id === 'FTC') && drugs.some(d => d.id === '3TC');

  return (
    <article className="lab-report">
      {/* Running footer on every page: page margin boxes. */}
      <style>
        {`@page { @bottom-left { content: ${cssString(`Report date ${date}`)}; } }`}
      </style>

      <header className="lab-header">
        <h1>HIV-1 Drug Resistance Explorer — Analysis Report</h1>
        <dl className="lab-meta">
          <div>
            <dt>Report date</dt>
            <dd>{date}</dd>
          </div>
          <div>
            <dt>Algorithm</dt>
            <dd>
              {ruleSet.name} {ruleSet.version}
            </dd>
          </div>
        </dl>
      </header>

      <section>
        <h2>1. Sample information</h2>
        <table className="lab-facts">
          <tbody>
            <tr>
              <th scope="row">Sample ID (FASTA header)</th>
              <td>{sample.id}</td>
            </tr>
            <tr>
              <th scope="row">Sequence length</th>
              <td>{sample.lengthNt.toLocaleString('en-US')} nt</td>
            </tr>
            <tr>
              <th scope="row">RT coverage</th>
              <td>
                Codons {sample.codonRange[0]}–{sample.codonRange[1]}
              </td>
            </tr>
            <tr>
              <th scope="row">Ambiguous bases</th>
              <td>{sample.ambiguousBases}</td>
            </tr>
            <tr>
              <th scope="row">QC status</th>
              <td>
                <strong>Passed</strong>
                {qcDetail ? ` — ${qcDetail}` : ''}
              </td>
            </tr>
            {notes.map(note => (
              <tr key={note}>
                <th scope="row">Note</th>
                <td>{note}</td>
              </tr>
            ))}
            {sample.synthetic && (
              <tr>
                <th scope="row">Note</th>
                <td>Synthetic demonstration sequence, not a sequenced patient sample.</td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      <section>
        <h2>2. Results</h2>
        <table className="lab-table">
          <thead>
            <tr>
              <th scope="col">Drug</th>
              <th scope="col">{hivdb} level</th>
              <th scope="col" className="num">
                {hivdb} score
              </th>
              <th scope="col" className="flag">
                Flag
              </th>
              {model && (
                <th scope="col" className="lab-model-col">
                  Our model (experimental)
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {drugs.map(d => {
              const m = model?.get(d.id);
              const flagged = d.level !== 'susceptible';
              return (
                <tr key={d.id} className={flagged ? 'flagged' : undefined}>
                  <td>
                    {d.id} <span className="lab-grey">{d.name}</span>
                  </td>
                  <td>{LEVEL_TEXT[d.level]}</td>
                  <td className="num">{d.score}</td>
                  <td className="flag">{LEVEL_FLAG[d.level]}</td>
                  {model && (
                    <td className="lab-model-col">
                      {m ? `${formatFold(m.predictedFold)} · ${LEVEL_TEXT[m.level]}` : '—'}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
        <p className="lab-small">
          Reference ({hivdb} score): {SCORE_RANGES}. Flag: PL potential low-level, L low-level,
          I intermediate, H high-level; blank means susceptible.
          {hasFtc && ' FTC is scored with the 3TC rules (and the 3TC model).'}
          {model && ' Our model gives a predicted fold change in susceptibility; it is experimental, and the HIVdb result is the reference.'}
        </p>
        {data.unsupportedDrugs.length > 0 && (
          <p className="lab-small">
            Not scored: {data.unsupportedDrugs.map(u => u.id).join(', ')} (outside this tool&apos;s scope).
          </p>
        )}
      </section>

      <section>
        <h2>3. Mutations detected</h2>
        {changes.length === 0 ? (
          <p>No differences from the HXB2 reference in the analysed region.</p>
        ) : (
          <table className="lab-table">
            <thead>
              <tr>
                <th scope="col" className="num pos">
                  RT position
                </th>
                <th scope="col">Change</th>
                <th scope="col" className="codon">Codon</th>
                <th scope="col">Type</th>
              </tr>
            </thead>
            <tbody>
              {changes.map(c => (
                <tr key={`${c.kind}-${c.position}-${c.change}`}>
                  <td className="num pos">{c.position}</td>
                  <td>{c.change}</td>
                  <td className="lab-mono codon">{c.codon}</td>
                  <td>{c.scored ? c.kind : `${c.kind} (not scored)`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section>
        <h2>4. Interpretation</h2>
        <ul className="lab-interpretation">
          {drugs.map(d => {
            const behind = contributionText(d);
            const m = model?.get(d.id);
            return (
              <li key={d.id}>
                <strong>
                  {d.id}: {LEVEL_TEXT[d.level]}
                </strong>{' '}
                (score {d.score}).{' '}
                {behind
                  ? `Scored mutations: ${behind}.`
                  : 'No detected mutation carries a penalty for this drug.'}
                {m && (
                  <span className="lab-grey">
                    {` Our model: ${formatFold(m.predictedFold)}, ${LEVEL_TEXT[m.level].toLowerCase()}${
                      m.level === d.level ? ', same level.' : ', a different level from HIVdb.'
                    }`}
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      <div className="lab-closing">
        <section>
          <h2>5. Method</h2>
          <p>
            FASTA input → translation → semi-global alignment to HXB2 reverse transcriptase →
            quality control → mutation calling → penalty scoring.
          </p>
          <p>
            Scores and levels use the Stanford University HIV Drug Resistance Database algorithm
            ({ruleSet.name} {ruleSet.version}, hivdb.stanford.edu), applied by this tool; this report
            is not produced or reviewed by Stanford.
          </p>
          {model && (
            <p>
              Our model is experimental: a linear model of fold change trained on Stanford&apos;s
              genotype–phenotype datasets. On held-out isolates it is comparable to HIVdb, not
              better, and it is not validated for any clinical use.
            </p>
          )}
        </section>

        <div className="lab-disclaimer" role="note">
          Educational analysis, not for clinical decisions.
        </div>
      </div>
    </article>
  );
}
