interface Props {
  pdfBase64?: string;
  pdfUrl?: string;
  height?: number | string;
}

export function PdfViewer({ pdfBase64, pdfUrl, height = '100%' }: Props) {
  let rawSrc: string | null = null;
  if (pdfBase64) {
    if (pdfBase64.startsWith('http://') || pdfBase64.startsWith('https://')) {
      rawSrc = pdfBase64;
    } else {
      rawSrc = pdfBase64.startsWith('data:')
        ? pdfBase64
        : `data:application/pdf;base64,${pdfBase64}`;
    }
  } else if (pdfUrl) {
    rawSrc = pdfUrl;
  }

  const src = rawSrc
    ? (rawSrc.includes('#') ? rawSrc : `${rawSrc}#toolbar=0&navpanes=0`)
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
    <object
      data={src}
      type="application/pdf"
      style={{
        width: '100%',
        height,
        border: 'none',
        borderRadius: 'var(--radius-lg)',
        background: '#fff',
        display: 'block',
      }}
    >
      <iframe
        src={src}
        style={{
          width: '100%',
          height: '100%',
          border: 'none',
          borderRadius: 'var(--radius-lg)',
          background: '#fff',
        }}
        title="PDF Preview"
      />
    </object>
  );
}
