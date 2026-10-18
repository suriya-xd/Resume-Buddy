interface Props {
  pdfBase64?: string;
  pdfUrl?: string;
  height?: number | string;
}

export function PdfViewer({ pdfBase64, pdfUrl, height = '100%' }: Props) {
  const src = pdfBase64
    ? `data:application/pdf;base64,${pdfBase64}#toolbar=0&navpanes=0`
    : pdfUrl
    ? `${pdfUrl}#toolbar=0&navpanes=0`
    : null;

  if (!src) {
    return (
      <div style={{
        height, display: 'flex', alignItems: 'center', justifyContent: 'center',
        background: 'var(--bg-elevated)', borderRadius: 'var(--radius-lg)',
        color: 'var(--text-muted)', fontSize: 14
      }}>
        No PDF available
      </div>
    );
  }

  return (
    <iframe
      src={src}
      style={{
        width: '100%',
        height,
        border: 'none',
        borderRadius: 'var(--radius-lg)',
        background: '#fff',
      }}
      title="PDF Preview"
    />
  );
}
