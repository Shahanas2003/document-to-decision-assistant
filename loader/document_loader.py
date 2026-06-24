"""Document loading utilities.

The loader converts supported document formats into plain text so the extraction
agent can process one clean text string, regardless of the uploaded file type.
"""

from langchain_unstructured import UnstructuredLoader


def load_document(file_path: str) -> str:
    """Load a supported document file and return cleaned plain text."""
    try:
        # UnstructuredLoader detects the file type and extracts document text
        # from supported formats such as PDF, DOCX, EML, and TXT.
        loader = UnstructuredLoader(file_path)
        documents = loader.load()

        if not documents:
            raise ValueError("No content extracted from document.")

        # Combine extracted chunks into the single text input used by prompts.
        cleaned_text = "\n".join(
            doc.page_content.strip()
            for doc in documents
            if doc.page_content and doc.page_content.strip()
        )

        if not cleaned_text:
            raise ValueError("No readable text extracted from document.")

        return cleaned_text.strip()

    except Exception as exc:
        raise RuntimeError(f"Failed to load document: {str(exc)}") from exc
