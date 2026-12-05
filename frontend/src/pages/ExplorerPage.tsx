/**
 * The single-screen explorer, divided by hairlines and whitespace only.
 *
 *   header band -> toolbar -> rule -> FIG. 1 line ->
 *   [ figure 740 | rule | results table 444 ] -> rule ->
 *   [TABLE 1: HIVdb beside our model -> rule] -> [TABLE 2: model evaluation -> rule] ->
 *   sequence window -> rule -> footer
 *
 * The two model tables show only when there is something to show: TABLE 1
 * when the response carries modelScores, TABLE 2 when GET /model-eval answers.
 *
 * The page owns `highlightedId`. The figure and the results table are one
 * structure: hovering a row lights its node and the reverse, so both get the
 * same id and the same setter. Ids are defined in `domain/graph.ts`.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { Divider } from "@astryxdesign/core/Divider";
import {
  HStack,
  Layout,
  LayoutContent,
  VStack,
} from "@astryxdesign/core/Layout";
import { Text } from "@astryxdesign/core/Text";

import { Footer } from "../components/Footer";
import { LabReport } from "../components/LabReport";
import { ModelComparison } from "../components/ModelComparison";
import { ModelEvaluation } from "../components/ModelEvaluation";
import { HeaderBand } from "../components/HeaderBand";
import { NetworkFigure } from "../components/NetworkFigure";
import { ResultsTable } from "../components/ResultsTable";
import { SequenceStrip } from "../components/SequenceStrip";
import { Toolbar } from "../components/Toolbar";
import "../page.css";
import { analyze, AnalyzeError } from "../api/analyze";
import { fetchModelEvaluation, modelScoresById } from "../api/model";
import { demoResponse } from "../data/demo-response";
import type { AnalysisResponse, ModelEvaluation as Evaluation } from "../domain/types";

export function ExplorerPage({
  initial = demoResponse,
}: {
  initial?: AnalysisResponse;
}) {
  // null after a failed analysis: an old result must not sit under a new error.
  const [data, setData] = useState<AnalysisResponse | null>(initial);
  const [highlightedId, setHighlightedId] = useState<string | null>(null);
  const [rowOrder, setRowOrder] = useState<string[] | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Held-out evaluation of our model; stays null without a backend.
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  const modelScores = useMemo(() => (data ? modelScoresById(data) : null), [data]);

  useEffect(() => {
    const controller = new AbortController();
    fetchModelEvaluation(controller.signal).then((e) => {
      if (!controller.signal.aborted) setEvaluation(e);
    });
    return () => controller.abort();
  }, []);

  // The plate is designed at 1184px: the figure is 740 and the table 443, and
  // the nodes only line up with the table rows while neither column shrinks.
  // Below that width, scale the whole plate down instead of letting the
  // columns squeeze (which wraps the level text and pushes rows off their
  // nodes). Projectors are often 1024 wide.
  useEffect(() => {
    const fit = () => {
      const zoom = Math.max(0.5, Math.min(1, (window.innerWidth - 32) / 1184));
      document.documentElement.style.setProperty("--plate-zoom", String(zoom));
    };
    fit();
    window.addEventListener("resize", fit);
    return () => window.removeEventListener("resize", fit);
  }, []);

  // Only the newest request may write results. Pressing Analyze twice, or
  // choosing a file mid-request, must never let a slow old reply win.
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  const runAnalysis = useCallback(async (fasta: string) => {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setIsLoading(true);
    setError(null);
    try {
      const result = await analyze(fasta, controller.signal);
      if (controller.signal.aborted) return;
      setData(result);
      setRowOrder(null); // a new result starts in its own default order
      setHighlightedId(null);
    } catch (e) {
      if (controller.signal.aborted) return;
      setData(null);
      setRowOrder(null);
      setHighlightedId(null);
      setError(
        e instanceof AnalyzeError
          ? e.message
          : "Something went wrong while analysing the sequence.",
      );
    } finally {
      if (!controller.signal.aborted) setIsLoading(false);
    }
  }, []);

  // The PDF report is the browser's own print. In print the page is swapped for
  // LabReport (see print.css). No server round trip.
  const sampleId = data?.sample.id;
  const downloadReport = useCallback(() => {
    if (!sampleId) return; // nothing to report after a failed analysis
    const previous = document.title;
    document.title = `HIV-1 resistance report - ${sampleId}`;
    window.addEventListener(
      "afterprint",
      () => {
        document.title = previous;
      },
      { once: true },
    );
    window.print();
  }, [sampleId]);

  // The table can re-emit an identical order on every render; keep state still
  // unless the order actually changed.
  const handleOrderChange = useCallback((ids: string[]) => {
    setRowOrder((prev) =>
      prev && prev.length === ids.length && prev.every((id, i) => id === ids[i])
        ? prev
        : ids,
    );
  }, []);

  return (
    <Layout height="fill">
      <LayoutContent role="main" padding={0}>
        <HStack hAlign="center" paddingInline={4} paddingBlock={6}>
          <VStack width="100%" maxWidth={1184} gap={0} className="plate-page">
            <HeaderBand data={data} />
            <Toolbar
              isLoading={isLoading}
              error={error}
              onAnalyze={runAnalysis}
              onEdit={() => setError(null)}
              onDownloadReport={downloadReport}
            />

            {data && (
              <>
                {/* FIG. 1 caption sits above the figure. */}
                <HStack gap={3} vAlign="center" paddingBlock={4}>
                  <Text weight="bold" type="label">
                    FIG. 1
                  </Text>
                  <Text>
                    <em>
                      Mutation–drug network for {data.sample.id}. Wash depth gives
                      resistance level; names are in the key.
                    </em>
                  </Text>
                </HStack>
                <Divider />

                <HStack gap={0} vAlign="stretch">
                  <VStack width={740}>
                    <NetworkFigure
                      data={data}
                      highlightedId={highlightedId}
                      onHighlight={setHighlightedId}
                      rowOrder={rowOrder}
                    />
                  </VStack>
                  <Divider orientation="vertical" />
                  <VStack width={443}>
                    <ResultsTable
                      data={data}
                      highlightedId={highlightedId}
                      onHighlight={setHighlightedId}
                      onOrderChange={handleOrderChange}
                    />
                  </VStack>
                </HStack>

                <Divider />
                {modelScores && (
                  <>
                    <ModelComparison data={data} scores={modelScores} />
                    <Divider />
                  </>
                )}
                {evaluation && (
                  <>
                    <ModelEvaluation evaluation={evaluation} />
                    <Divider className="plate-no-print" />
                  </>
                )}
                <SequenceStrip data={data} />
                <Divider />
                <Footer data={data} />
              </>
            )}
          </VStack>
        </HStack>
        {data && <LabReport data={data} />}
      </LayoutContent>
    </Layout>
  );
}
