import Editor from '@monaco-editor/react';

interface Props {
  value: string;
  onChange?: (val: string) => void;
  readOnly?: boolean;
  height?: string | number;
}

export function LatexEditor({ value, onChange, readOnly = false, height = '100%' }: Props) {
  return (
    <Editor
      height={height}
      language="latex"
      value={value}
      theme="vs-dark"
      onChange={(v) => onChange?.(v ?? '')}
      options={{
        readOnly,
        minimap: { enabled: false },
        fontSize: 13,
        fontFamily: "'JetBrains Mono', monospace",
        lineNumbers: 'on',
        wordWrap: 'on',
        scrollBeyondLastLine: false,
        automaticLayout: true,
        padding: { top: 16, bottom: 16 },
        renderLineHighlight: 'gutter',
      }}
    />
  );
}
