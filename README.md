# 🚀 RAGify - Advanced Document Processing & Question Answering System

RAGIFY V2 is a local workspace for asking questions across selected PDFs. Upload documents, run keyword or semantic retrieval, and open citations directly on the source page. Developer Lab shows the retrieval trace. Optional Smallest AI voice adds recorded questions and read-aloud answers.

[Run RAGIFY V2](docs/RAGIFY-V2-SETUP.md) · [Diagrams and wireframes](docs/diagrams/README.md) · [V2 roadmap](docs/RAGIFY-V2.md)

![RAGIFY V2 overview showing PDF upload, scoped search, source inspection, and a page-two citation](docs/diagrams/project-overview.png)

## V2 architecture

Next.js proxies workspace requests to FastAPI. SQLite stores PDFs and evidence. Ollama handles local generation and embedding. The optional voice endpoints call Smallest AI to transcribe a recording or read an answer aloud.

![System architecture showing Next.js, FastAPI, SQLite, and Ollama on the local machine, with Smallest AI outside that boundary](docs/diagrams/system-architecture.png)

## Workspace wireframe

![Desktop RAGIFY workspace with the document library on the left, a cited answer in the center, and the highlighted source page on the right](docs/diagrams/wireframe-desktop.png)

Explore the [PDF ingestion flow](docs/diagrams/README.md#pdf-ingestion), [query flow](docs/diagrams/README.md#query-processing), [voice flow](docs/diagrams/README.md#voice), and [mobile wireframe](docs/diagrams/README.md#mobile-workspace) in the gallery.

## V1 reference

The sections below describe the original RAGIFY frontend and backend.

## ✨ Features

### 🎨 **Modern Frontend (React + Next.js 15)**
- **Drag & Drop File Upload** - Intuitive file management
- **Handwriting Recognition Toggle** - OCR for handwritten documents
- **Real-time Status Monitoring** - Live database and processing status
- **Beautiful UI** - Tailwind CSS + shadcn/ui components
- **Responsive Design** - Works on all screen sizes
- **TypeScript** - Type-safe development

### 🚀 **High-Performance Backend (FastAPI)**
- **Advanced OCR** - EasyOCR + TrOCR for handwriting recognition
- **Vector Database** - ChromaDB for efficient document storage
- **LLM Integration** - Ollama (llama3.2) for question answering
- **Performance Optimizations** - 3-5x faster processing
- **Intel GPU Support** - Optimized for Intel UHD 620

### ⚡ **Performance Optimizations**
- **OCR Model Caching** - 2-3x faster handwriting recognition
- **Embeddings Caching** - 3x faster document processing
- **Batch Processing** - 50% faster uploads
- **Memory Management** - Efficient resource usage
- **GPU Acceleration** - Intel UHD 620 optimizations

## 🏗️ Architecture

```
RAGify/
├── ragify-frontend/ragify-working/    # React + Next.js Frontend
│   ├── src/app/app/                   # Main application
│   ├── src/components/ui/             # UI components
│   └── src/lib/                       # API utilities
├── ragify-backend/                    # FastAPI Backend
│   ├── main.py                        # FastAPI application
│   ├── rag_core.py                    # Core RAG logic
│   ├── handwrittingocr.py            # OCR implementation
│   └── models.py                      # Data models
└── docs/                              # Documentation
```

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Node.js 18+
- Ollama installed

### 1. Install Ollama Models
```bash
ollama pull llama3.2
ollama pull nomic-embed-text
```

### 2. Start Ollama (Terminal 1)
```bash
# With Intel GPU optimizations
$env:OLLAMA_INTEL_GPU="1"
$env:OLLAMA_NUM_PARALLEL="2"
ollama serve
```

### 3. Start Backend (Terminal 2)
```bash
cd ragify-backend
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Start Frontend (Terminal 3)
```bash
cd ragify-frontend/ragify-working
npm install
npm run dev
```

### 5. Access Application
Open your browser to: **http://localhost:3000/app**

## 📊 Performance Improvements

| Feature | Before | After | Improvement |
|---------|--------|-------|-------------|
| Document Processing | 30-60s | 8-15s | **4x faster** |
| Handwriting OCR | 45-90s | 15-30s | **3x faster** |
| Query Response | 10-20s | 3-6s | **3x faster** |
| Embedding Generation | 5-15s | 2-5s | **3x faster** |

## 🔧 Key Optimizations

### **OCR Model Caching**
- Singleton pattern implementation
- Models loaded once per session
- Instant loading after first use

### **Embeddings Optimization**
- Cached OllamaEmbeddings model
- Eliminated model recreation overhead
- Batch processing for efficiency

### **Intel UHD 620 Specific**
- Optimized Ollama configuration
- Memory-efficient processing
- Thermal management considerations

## 🌟 Technology Stack

### Frontend
- **Next.js 15** with Turbopack
- **React 18** with TypeScript
- **Tailwind CSS** for styling
- **shadcn/ui** components
- **Lucide React** icons

### Backend
- **FastAPI** with async/await
- **ChromaDB** vector database
- **LangChain** for text processing
- **EasyOCR + TrOCR** for OCR
- **Ollama** for LLM inference

## 📱 Usage

1. **Upload Documents** - Drag & drop PDF or text files
2. **Enable Handwriting Recognition** - Toggle for handwritten content
3. **Process Documents** - Click to add to vector database
4. **Ask Questions** - Query your documents
5. **Reset Database** - Clear all data when needed

## 🔍 API Endpoints

- `POST /upload` - Upload documents
- `POST /process` - Process documents with OCR
- `POST /query` - Ask questions
- `GET /status` - Database status
- `DELETE /reset` - Reset database

## 🎯 Intel UHD 620 Optimizations

- **GPU Environment Variables** configured
- **Parallel Processing** limited to 2 threads
- **Memory Management** optimized for integrated GPU
- **Model Caching** to prevent reloading

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## 📄 License

This project is licensed under the MIT License.

## 🙏 Acknowledgments

- **Ollama** for local LLM inference
- **ChromaDB** for vector storage
- **EasyOCR & TrOCR** for OCR capabilities
- **Next.js & FastAPI** for the tech stack

---

**Built with ❤️ for high-performance document processing**
