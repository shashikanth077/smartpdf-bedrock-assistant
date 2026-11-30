export default function AppHeader() {
  return (
    <header className="app-header navbar border-bottom">
      <div className="container-xl">
        <a className="navbar-brand d-flex align-items-center gap-2 fw-bold" href="/">
          <img src="/favicon.svg" alt="" width="28" height="28" />
          SmartPDF
        </a>
        <span className="small text-body-secondary d-none d-sm-inline">
          AI PDF chat · Amazon Bedrock RAG
        </span>
      </div>
    </header>
  );
}
