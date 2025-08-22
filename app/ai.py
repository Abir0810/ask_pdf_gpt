import os
import fitz  # PyMuPDF for better PDF text extraction
from docx import Document
import chromadb
import openai
from dotenv import load_dotenv
import re
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File
from sentence_transformers import SentenceTransformer
import hashlib
from typing import Optional, Dict, List

# Load environment variables
load_dotenv()

# Initialize directories and clients
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection(name="documents")
embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

# Load API Key from environment
openai.api_key = os.getenv("OPENAI_API_KEY")

def generate_document_id(text: str) -> str:
    """Generate a consistent document ID from text content"""
    return hashlib.md5(text.encode()).hexdigest()

def extract_text(file_path: str) -> str:
    """Extract text from supported documents."""
    if file_path.endswith(".pdf"):
        return extract_text_from_pdf(file_path)
    elif file_path.endswith(".docx"):
        return extract_text_from_docx(file_path)
    elif file_path.endswith(".txt"):
        return extract_text_from_txt(file_path)
    raise ValueError("Unsupported file format")

def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract text from PDFs using PyMuPDF (fitz) for better accuracy."""
    try:
        doc = fitz.open(pdf_path)
        text = ""
        for page in doc:
            text += page.get_text("text") + "\n"
        return text.strip()
    except Exception as e:
        raise ValueError(f"Failed to extract PDF text: {str(e)}")

def extract_text_from_docx(docx_path: str) -> str:
    """Extract text from DOCX files."""
    try:
        doc = Document(docx_path)
        return "\n".join([para.text for para in doc.paragraphs])
    except Exception as e:
        raise ValueError(f"Failed to extract DOCX text: {str(e)}")

def extract_text_from_txt(txt_path: str) -> str:
    """Extract text from TXT files."""
    try:
        with open(txt_path, "r", encoding="utf-8") as file:
            return file.read()
    except Exception as e:
        raise ValueError(f"Failed to extract TXT text: {str(e)}")

def generate_summary(text: str) -> str:
    """Generate a summary of the document using GPT-4o."""
    try:
        prompt = f"Summarize this document concisely in 3-5 bullet points:\n{text[:3000]}"
        response = openai.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        return format_text(response.choices[0].message.content)
    except Exception as e:
        raise ValueError(f"Failed to generate summary: {str(e)}")

def format_text(text: str) -> str:
    """Handle proper text formatting including bold, links, numbers, and bullet points."""
    if not text:
        return ""
    
    # Formatting rules
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)  # Bold text
    text = re.sub(r'\bhttps?://\S+\b', lambda match: f'<a href="{match.group(0)}" target="_blank">{match.group(0)}</a>', text)  # Links
    text = re.sub(r'•\s*', '➡️ ', text)  # Bullet points
    text = re.sub(r'\b\d+\.\s', lambda match: f'<b>{match.group(0)}</b>', text)  # Numbered lists
    text = re.sub(r'([\w\.-]+@[\w\.-]+\.\w+)', r'<a href="mailto:\1">\1</a>', text)  # Emails
    return text.replace("\n", "<br>")  # Preserve line breaks
def store_document(text: str, metadata: Optional[Dict] = None) -> str:
    """Store document text in ChromaDB with proper error handling."""
    if not text.strip():
        raise ValueError("Cannot store empty document")
    
    doc_id = generate_document_id(text)
    embedding = embedding_model.encode(text).tolist()
    
    try:
        # First delete any existing document with same ID to prevent duplicates
        existing_ids = collection.get(ids=[doc_id])["ids"]
        if existing_ids:
            collection.delete(ids=[doc_id])
        
        # Add new document
        collection.add(
            documents=[text],
            embeddings=[embedding],
            metadatas=[metadata] if metadata else None,
            ids=[doc_id]
        )
        return doc_id
    except Exception as e:
        raise ValueError(f"Failed to store document: {str(e)}")

def retrieve_text(query: str, n_results: int = 1) -> str:
    """Retrieve the most relevant document chunk using ChromaDB."""
    if not query.strip():
        return "No query provided"
    
    try:
        query_embedding = embedding_model.encode(query).tolist()
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results
        )
        
        if not results["documents"]:
            return "No relevant content found."
        
        # Join all retrieved documents with separator
        return "\n\n---\n\n".join(results["documents"][0])
    except Exception as e:
        return f"Error retrieving content: {str(e)}"

def ask_openai(question: str, context: str) -> str:
    """Query OpenAI GPT-4o with relevant text."""
    if not question.strip() or not context.strip():
        return "Please provide both a question and context"
    
    try:
        prompt = f"""Document Context:
        {context}  # Limit context size
        
        User Question: {question}
        
        Instructions:
        1. Answer only using the document's context
        2. If unsure, say "This information is not in the document"
        3. Keep answers concise and accurate
        
        Answer:"""
        
        response = openai.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        return format_text(response.choices[0].message.content)
    except Exception as e:
        return f"Error generating answer: {str(e)}"

def is_question_related(question, document_text):
    """Use OpenAI to check if the question is related to the document content."""
    prompt = f"""
    You are an AI assistant. Your job is to determine whether the given question is related to the document.
    
    - Even if the wording of the question is slightly different, consider it related if it refers to the same concept.
    - Be flexible in understanding numerical references (e.g., "feature number 3" and "feature 3" and "key feature 3" should be treated the same).
    - If the question is asking about something clearly inside the document, respond with "YES".
    - If the question is completely unrelated to the document, respond with "NO".
    - any conversation starters or endigns are related to the document. 
    Document: 
    {document_text}

    Question: {question}

    Respond only with "YES" or "NO".
    """
    print(prompt)
    response = openai.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}]
    )

    return "YES" in response.choices[0].message.content.upper()

def clear_collection() -> bool:
    """Safely clear all documents from the collection."""
    try:
        # First check if collection has any documents
        existing_ids = collection.get()["ids"]
        if not existing_ids:
            return True  # Already empty
        
        collection.delete(ids=existing_ids)
        return True
    except Exception as e:
        print(f"Error clearing collection: {str(e)}")
        return False

def process_uploaded_file(file: UploadFile) -> dict:
    """Process an uploaded file and return document info."""
    try:
        # Save the uploaded file
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            buffer.write(file.file.read())
        
        # Extract text
        text = extract_text(file_path)
        
        # Generate summary
        summary = generate_summary(text)
        
        # Store in ChromaDB
        doc_id = store_document(text, {"filename": file.filename})
        
        return {
            "id": doc_id,
            "filename": file.filename,
            "summary": summary,
            "text_length": len(text)
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File processing failed: {str(e)}"
        )