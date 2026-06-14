import re
from pathlib import Path

from local_rag_core.ingest.loader import BaseLoader, Document


class MarkdownLoader(BaseLoader):
    """Loads Markdown files and splits them into Documents based on header hierarchy."""
    def load(self, file_path: Path) -> list[Document]:
        file_path = Path(file_path).resolve()
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
            
        with open(file_path, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
            
        documents: list[Document] = []
        current_headers: list[str] = []
        current_text_lines: list[str] = []
        
        # Matches Markdown headings (e.g., '# Title' or '### Subheading')
        heading_re = re.compile(r'^(#{1,6})\s+(.+)$')
        
        def commit_document():
            text = "".join(current_text_lines).strip()
            if text:
                section_path = " > ".join(current_headers) if current_headers else None
                title = current_headers[-1] if current_headers else file_path.name
                
                metadata = {
                    "source_path": str(file_path),
                    "title": title,
                    "section": section_path,
                    "file_type": "md"
                }
                documents.append(Document(text=text, metadata=metadata))
            current_text_lines.clear()

        for line in lines:
            match = heading_re.match(line)
            if match:
                # Save previous section content
                commit_document()
                
                hashes, title_text = match.groups()
                level = len(hashes)
                title_text = title_text.strip()
                
                # Truncate hierarchy to parent levels
                current_headers = current_headers[:level - 1]
                # Pad levels if hierarchy skips levels (e.g. H1 directly to H3)
                while len(current_headers) < level - 1:
                    current_headers.append("")
                current_headers.append(title_text)
            else:
                current_text_lines.append(line)
                
        # Commit remaining text at end of file
        commit_document()
        
        return documents
