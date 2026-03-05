'use client';
import React, { useState } from 'react';
import axios from 'axios';

const API_URL = 'http://localhost:8000'; // Change this to your deployed API URL

const QAGenerator = () => {
  const [file, setFile] = useState<File | null>(null);
  const [uploadedText, setUploadedText] = useState('');
  const [fileInfo, setFileInfo] = useState<{ file_id: string; filename: string } | null>(null);
  const [jdText, setJdText] = useState('');
  const [qaResult, setQaResult] = useState<any>(null);
  const [details, setDetails] = useState<any>(null);
  const [answerInput, setAnswerInput] = useState('');
  const [followup, setFollowup] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [selectedModel, setSelectedModel] = useState('auto'); // Default to auto

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      setFile(e.target.files[0]);
    }
  };

  const uploadResume = async () => {
    if (!file) return alert('Please select a file');
    const formData = new FormData();
    formData.append('file', file);
    setLoading(true);
    try {
      const res = await axios.post(`${API_URL}/upload`, formData);
      const data = res.data as { text: string; file_id: string; filename: string };
      setUploadedText(data.text);
      setFileInfo({ file_id: data.file_id, filename: data.filename });
      setDetails(null);
      setQaResult(null);
      alert('File uploaded successfully!');
    } catch (err) {
      console.error(err);
      alert('Upload failed.');
    } finally {
      setLoading(false);
    }
  };

  const extractDetails = async () => {
    if (!uploadedText) return;
    setLoading(true);
    try {
      const formData = new FormData();
      formData.append('text', uploadedText);
      const res = await axios.post(`${API_URL}/extract-details`, formData);
      setDetails(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const generateQA = async () => {
    if (!jdText || !uploadedText) return;
    setLoading(true);
    try {
      const formData = new FormData();
      formData.append('jd', jdText);
      formData.append('resume', uploadedText);
      formData.append('model', selectedModel);
      const res = await axios.post(`${API_URL}/generate-qa`, formData);
      setQaResult(res.data);
    } catch (err) {
      console.error(err);
      alert('Failed to generate Q&A');
    } finally {
      setLoading(false);
    }
  };

  const generateFollowup = async () => {
    if (!answerInput) return;
    setLoading(true);
    try {
      const formData = new FormData();
      formData.append('answer', answerInput);
      formData.append('model', selectedModel);
      const res = await axios.post(`${API_URL}/followup`, formData);
      setFollowup(res.data);
    } catch (err) {
      console.error(err);
      alert('Failed to generate follow-up');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto p-6">
      <h1 className="text-3xl font-bold mb-6 text-center">Interview Q&A Generator</h1>

      {/* 🔄 Model Selector */}
      <div className="mb-6">
        <label className="font-semibold mr-2">Select Model:</label>
        <select
          value={selectedModel}
          onChange={(e) => setSelectedModel(e.target.value)}
          className="border px-2 py-1 rounded"
        >
          <option value="auto">Auto (Best Available)</option>
          <option value="gemini">Gemini</option>
          <option value="groq">Groq (LLama3/Mixtral)</option>
          <option value="openai">OpenAI</option>
          <option value="openrouter">OpenRouter</option>
        </select>
      </div>

      {/* Upload Section */}
      <div className="space-y-4 border p-4 rounded-lg shadow mb-6">
        <input type="file" accept=".pdf,.docx" onChange={handleFileChange} />
        <button
          className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700"
          onClick={uploadResume}
          disabled={loading}
        >
          Upload Resume
        </button>
      </div>

      {uploadedText && (
        <div className="mb-6">
          <h2 className="text-xl font-semibold mb-2">Extracted Resume Text</h2>
          <textarea value={uploadedText} readOnly className="w-full border rounded p-2 h-40" />
        </div>
      )}

      {/* JD and Buttons */}
      <div className="mb-6">
        <textarea
          placeholder="Paste Job Description here..."
          className="w-full border rounded p-2 h-32 mb-4"
          value={jdText}
          onChange={(e) => setJdText(e.target.value)}
        />
        <button
          className="bg-green-600 text-white px-4 py-2 rounded hover:bg-green-700 mr-2"
          onClick={generateQA}
          disabled={loading}
        >
          Generate Q&A
        </button>
        <button
          className="bg-yellow-500 text-white px-4 py-2 rounded hover:bg-yellow-600"
          onClick={extractDetails}
          disabled={loading}
        >
          Extract Personal Details
        </button>
      </div>

      {qaResult && (
        <div className="mb-6 border p-4 rounded bg-gray-50">
          <h2 className="text-xl font-semibold mb-2">Generated Q&A</h2>
          <pre className="whitespace-pre-wrap text-sm bg-white p-2 rounded border">
            {JSON.stringify(qaResult, null, 2)}
          </pre>
          {qaResult.model_used && (
            <p className="text-sm italic text-gray-600 mt-2">Model used: {qaResult.model_used}</p>
          )}
        </div>
      )}

      {details && (
        <div className="mb-6 border p-4 rounded bg-gray-50">
          <h2 className="text-xl font-semibold mb-2">Extracted Personal Details</h2>
          <ul className="list-disc ml-6 text-sm">
            {Object.entries(details).map(([key, value]) => (
              <li key={key}>
                <strong>{key}: </strong>{String(value)}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Follow-up */}
      <div className="mb-6">
        <textarea
          placeholder="Paste an answer here for follow-up..."
          className="w-full border rounded p-2 h-24 mb-2"
          value={answerInput}
          onChange={(e) => setAnswerInput(e.target.value)}
        />
        <button
          className="bg-purple-600 text-white px-4 py-2 rounded hover:bg-purple-700"
          onClick={generateFollowup}
          disabled={loading}
        >
          Generate Follow-Up
        </button>
      </div>

      {followup && (
        <div className="mb-6 border p-4 rounded bg-gray-50">
          <h2 className="text-xl font-semibold mb-2">Follow-Up Q&A</h2>
          <p className="text-sm"><strong>Q:</strong> {followup.question}</p>
          <p className="text-sm"><strong>A:</strong> {followup.answer}</p>
          {followup.model_used && (
            <p className="text-sm italic text-gray-600 mt-2">Model used: {followup.model_used}</p>
          )}
        </div>
      )}
    </div>
  );
};

export default QAGenerator;