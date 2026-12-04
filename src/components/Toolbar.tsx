import {useEffect, useRef, useState} from 'react';
import type {ChangeEvent} from 'react';

import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {TextArea} from '@astryxdesign/core/TextArea';

import {Label} from '../themes/plate/Label';

/** Largest FASTA file we will read into the page. A single HIV read is ~1 kB. */
const MAX_FILE_BYTES = 1_000_000;

interface ToolbarProps {
  isLoading: boolean;
  /** Plain-language reason the last analysis failed, or null. */
  error: string | null;
  onAnalyze: (fasta: string) => void;
  /** Clears `error` when the user starts a new attempt. */
  onEdit: () => void;
  onDownloadReport: () => void;
}

/**
 * Input row: pick a file or paste FASTA, run the analysis, export the report.
 *
 * The paste box is a one-row textarea, not a text input. A single-line input
 * strips newlines on paste, which would glue the `>header` line onto the first
 * bases and make every pasted FASTA invalid.
 */
export function Toolbar({
  isLoading,
  error,
  onAnalyze,
  onEdit,
  onDownloadReport,
}: ToolbarProps) {
  const [fasta, setFasta] = useState('');
  const [fileError, setFileError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const area = useRef<HTMLTextAreaElement>(null);

  // A pasted FASTA is several lines but the box is one. Leave it showing the
  // header, not wherever the paste happened to scroll it, unless the user is
  // typing in it.
  useEffect(() => {
    const el = area.current;
    if (el && document.activeElement !== el) el.scrollTop = 0;
  }, [fasta]);

  const shownError = fileError ?? error;

  const handleFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    // Reset so choosing the same file twice still fires `change`.
    e.target.value = '';
    if (!file) return;

    if (file.size > MAX_FILE_BYTES) {
      setFileError(`${file.name} is larger than 1 MB. A FASTA read should be a few kB.`);
      return;
    }
    try {
      const text = await file.text();
      setFileError(null);
      setFasta(text);
      onAnalyze(text);
    } catch {
      setFileError(`Could not read ${file.name}.`);
    }
  };

  return (
    <VStack gap={0}>
      <HStack gap={4} vAlign="center" paddingBlock={3} className="plate-toolbar">
        <Label>Sequence</Label>

        {/* The real file input stays hidden; the button below drives it. */}
        <input
          ref={fileInput}
          type="file"
          accept=".fa,.fasta,.fna,.txt,text/plain"
          hidden
          onChange={handleFile}
          aria-label="FASTA file"
        />
        <Button
          label="CHOOSE FASTA FILE"
          isDisabled={isLoading}
          onClick={() => fileInput.current?.click()}
        />

        <TextArea
          ref={area}
          label="FASTA text"
          isLabelHidden
          rows={1}
          width={340}
          hasSpellCheck={false}
          value={fasta}
          isDisabled={isLoading}
          onChange={(value) => {
            setFasta(value);
            setFileError(null);
            onEdit();
          }}
          placeholder="or paste FASTA text, >patient_001 …"
        />

        <Button
          variant="primary"
          label="ANALYZE"
          isLoading={isLoading}
          onClick={() => {
            setFileError(null);
            onAnalyze(fasta);
          }}
        />

        <StackItem size="fill" />
        <Button label="DOWNLOAD PDF REPORT" onClick={onDownloadReport} />
      </HStack>

      {shownError && (
        <HStack paddingBlockEnd={3} gap={2} role="alert">
          <Text weight="bold" color="accent" size="sm">
            Could not analyze.
          </Text>
          <Text size="sm">{shownError}</Text>
        </HStack>
      )}
      <Divider />
    </VStack>
  );
}
