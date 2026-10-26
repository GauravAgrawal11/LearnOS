"use client";

import React, { useEffect, useState } from "react";
import {
  HelpCircle,
  Plus,
  CheckCircle2,
  XCircle,
  Award,
  RefreshCw,
  BookOpen,
  ArrowRight,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { apiFetch } from "../apiClient";

export interface QuizQuestionItem {
  id: string;
  question: string;
  options: string[];
  correct_option_index: number;
  explanation: string;
  citation: string;
}

export interface QuizItem {
  id: string;
  project_id: string;
  title: string;
  questions: QuizQuestionItem[];
  created_at: string;
}

export interface AttemptResultDetail {
  question: string;
  chosen_index: number | null;
  correct_index: number;
  is_correct: boolean;
  explanation: string;
  citation: string;
}

export interface QuizAttemptResponse {
  id: string;
  quiz_id: string;
  score: number;
  max_score: number;
  percentage: number;
  details: Record<string, AttemptResultDetail>;
  created_at: string;
}

interface QuizzesViewProps {
  projectId: string;
  projectName: string;
}

export default function QuizzesView({ projectId, projectName }: QuizzesViewProps) {
  const [quizzes, setQuizzes] = useState<QuizItem[]>([]);
  const [activeQuizId, setActiveQuizId] = useState<string | null>(null);
  const [selectedAnswers, setSelectedAnswers] = useState<Record<string, number>>({});
  const [attemptResult, setAttemptResult] = useState<QuizAttemptResponse | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);

  // Generate Quiz Modal State
  const [showGenModal, setShowGenModal] = useState(false);
  const [quizTopic, setQuizTopic] = useState("");
  const [numQuestions, setNumQuestions] = useState(3);
  const [isGenerating, setIsGenerating] = useState(false);

  const fetchQuizzes = async () => {
    try {
      const items = await apiFetch<QuizItem[]>(`/projects/${projectId}/quizzes`);
      setQuizzes(items);
      if (items.length > 0 && !activeQuizId) {
        setActiveQuizId(items[0].id);
      }
    } catch (err: any) {
      console.error("Failed to load quizzes:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchQuizzes();
  }, [projectId]);

  const handleSelectQuiz = (quizId: string) => {
    setActiveQuizId(quizId);
    setSelectedAnswers({});
    setAttemptResult(null);
  };

  const handleOptionSelect = (questionId: string, optionIndex: number) => {
    if (attemptResult) return; // Prevent changing after submission
    setSelectedAnswers((prev) => ({
      ...prev,
      [questionId]: optionIndex,
    }));
  };

  const handleSubmitAttempt = async () => {
    if (!activeQuizId) return;
    setIsSubmitting(true);
    try {
      const res = await apiFetch<QuizAttemptResponse>(`/quizzes/${activeQuizId}/attempts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ selected_answers: selectedAnswers }),
      });
      setAttemptResult(res);
    } catch (err: any) {
      alert(`Failed to score quiz: ${err.message}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleGenerateQuiz = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsGenerating(true);
    try {
      const created = await apiFetch<QuizItem>(`/projects/${projectId}/quizzes/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: quizTopic.trim() ? `${quizTopic.trim()} Quiz` : `Mastery Quiz #${quizzes.length + 1}`,
          topic: quizTopic.trim() || undefined,
          num_questions: numQuestions,
        }),
      });
      setQuizzes([created, ...quizzes]);
      handleSelectQuiz(created.id);
      setShowGenModal(false);
      setQuizTopic("");
    } catch (err: any) {
      alert(`Quiz generation failed: ${err.message}`);
    } finally {
      setIsGenerating(false);
    }
  };

  const activeQuiz = quizzes.find((q) => q.id === activeQuizId);

  return (
    <div className="h-[calc(100vh-14rem)] flex gap-4">
      {/* Quiz List Sidebar */}
      <div className="w-72 flex flex-col bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-3 shadow-sm shrink-0">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <HelpCircle className="w-4 h-4 text-emerald-500" />
            <span>Quizzes ({quizzes.length})</span>
          </div>
          <button
            onClick={() => setShowGenModal(true)}
            className="inline-flex items-center gap-1 px-2.5 py-1 bg-emerald-50 hover:bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 rounded-lg text-xs font-medium transition-colors"
          >
            <Plus className="w-3.5 h-3.5" /> Generate
          </button>
        </div>

        <div className="flex-1 overflow-y-auto mt-2 space-y-1.5 pr-1">
          {loading ? (
            <div className="text-center py-8 text-xs text-slate-400">Loading quizzes...</div>
          ) : quizzes.length === 0 ? (
            <div className="text-center py-10 px-2 text-xs text-slate-400">
              No quizzes yet. Click &ldquo;Generate&rdquo; to synthesize grounded questions from your sources.
            </div>
          ) : (
            quizzes.map((q) => {
              const active = q.id === activeQuizId;
              return (
                <div
                  key={q.id}
                  onClick={() => handleSelectQuiz(q.id)}
                  className={`p-3 rounded-xl cursor-pointer transition-all border ${
                    active
                      ? "bg-emerald-50/80 border-emerald-200 dark:bg-emerald-950/40 dark:border-emerald-900 shadow-sm"
                      : "bg-white dark:bg-slate-800/40 border-transparent hover:border-slate-200 dark:hover:border-slate-700"
                  }`}
                >
                  <h4 className="text-xs font-semibold text-slate-900 dark:text-slate-100 truncate">
                    {q.title}
                  </h4>
                  <div className="flex items-center justify-between mt-2 text-[10px] text-slate-400">
                    <span>{q.questions?.length || 0} Questions</span>
                    <span>{new Date(q.created_at).toLocaleDateString()}</span>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Main Quiz View Pane */}
      <div className="flex-1 flex flex-col bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        {activeQuiz ? (
          <div className="flex-1 flex flex-col overflow-hidden">
            {/* Header */}
            <div className="px-6 py-4 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between bg-slate-50/50 dark:bg-slate-900/50">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-slate-100">
                  {activeQuiz.title}
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Grounded in verified project citations. Select your answer for each question.
                </p>
              </div>

              {attemptResult ? (
                <div className="flex items-center gap-3">
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-900 text-xs font-bold text-emerald-700 dark:text-emerald-300">
                    <Award className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                    <span>Score: {attemptResult.percentage}% ({attemptResult.score}/{attemptResult.max_score})</span>
                  </div>
                  <button
                    onClick={() => {
                      setAttemptResult(null);
                      setSelectedAnswers({});
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 transition-colors"
                  >
                    <RotateCcw className="w-3.5 h-3.5" /> Retake
                  </button>
                </div>
              ) : (
                <button
                  onClick={handleSubmitAttempt}
                  disabled={isSubmitting || Object.keys(selectedAnswers).length === 0}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white rounded-xl text-xs font-semibold shadow-sm transition-colors"
                >
                  {isSubmitting ? <RefreshCw className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
                  Submit Answers
                </button>
              )}
            </div>

            {/* Questions Container */}
            <div className="flex-1 overflow-y-auto p-6 space-y-6">
              {activeQuiz.questions.map((q, qIndex) => {
                const detail = attemptResult?.details?.[q.id];
                const isAnswered = selectedAnswers[q.id] !== undefined;

                return (
                  <div
                    key={q.id}
                    className="p-5 rounded-2xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-slate-850/50 space-y-4 shadow-sm"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-start gap-3">
                        <span className="w-6 h-6 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 text-xs font-bold flex items-center justify-center shrink-0">
                          {qIndex + 1}
                        </span>
                        <h4 className="text-sm font-semibold text-slate-900 dark:text-slate-100 leading-snug">
                          {q.question}
                        </h4>
                      </div>

                      {q.citation && (
                        <span className="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200 dark:bg-indigo-950/40 dark:text-indigo-300 dark:border-indigo-900">
                          {q.citation}
                        </span>
                      )}
                    </div>

                    {/* Options Grid */}
                    <div className="space-y-2 pl-9">
                      {q.options.map((opt, optIndex) => {
                        const isSelected = selectedAnswers[q.id] === optIndex;
                        let optionStyle =
                          "border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600 bg-white dark:bg-slate-800/60";

                        if (attemptResult) {
                          if (optIndex === q.correct_option_index) {
                            optionStyle =
                              "border-emerald-500 bg-emerald-50/80 dark:bg-emerald-950/40 text-emerald-900 dark:text-emerald-200 font-semibold";
                          } else if (isSelected && !detail?.is_correct) {
                            optionStyle =
                              "border-rose-500 bg-rose-50/80 dark:bg-rose-950/40 text-rose-900 dark:text-rose-200";
                          } else {
                            optionStyle = "border-slate-200 dark:border-slate-800 opacity-60";
                          }
                        } else if (isSelected) {
                          optionStyle =
                            "border-indigo-600 bg-indigo-50/60 dark:bg-indigo-950/40 text-indigo-900 dark:text-indigo-200 font-semibold ring-2 ring-indigo-600/20";
                        }

                        return (
                          <div
                            key={optIndex}
                            onClick={() => handleOptionSelect(q.id, optIndex)}
                            className={`p-3 rounded-xl border text-xs cursor-pointer flex items-center justify-between transition-all ${optionStyle}`}
                          >
                            <span>{opt}</span>
                            {attemptResult && optIndex === q.correct_option_index && (
                              <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 ml-2" />
                            )}
                            {attemptResult && isSelected && !detail?.is_correct && (
                              <XCircle className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0 ml-2" />
                            )}
                          </div>
                        );
                      })}
                    </div>

                    {/* Detailed Explanation Banner */}
                    {attemptResult && detail && (
                      <div className="mt-3 ml-9 p-3 rounded-xl bg-slate-50 dark:bg-slate-800 text-xs text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 space-y-1">
                        <span className="font-semibold text-slate-900 dark:text-slate-100">Explanation:</span>
                        <p>{detail.explanation}</p>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="h-full flex flex-col items-center justify-center text-center p-6 text-slate-400">
            <HelpCircle className="w-10 h-10 text-emerald-400 mb-3" />
            <h4 className="text-sm font-semibold text-slate-700 dark:text-slate-300">
              No Quiz Selected
            </h4>
            <p className="text-xs text-slate-500 max-w-sm mt-1">
              Select a quiz from the left or click &ldquo;+ Generate&rdquo; to synthesize a study quiz from project resources.
            </p>
          </div>
        )}
      </div>

      {/* Generate Quiz Modal */}
      {showGenModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200 dark:border-slate-800">
            <div className="flex items-center gap-2 mb-2 text-emerald-600 dark:text-emerald-400">
              <Sparkles className="w-5 h-5" />
              <h3 className="text-base font-bold text-slate-900 dark:text-slate-100">Generate Grounded Quiz</h3>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
              LearnOS synthesizes multiple-choice questions strictly from your indexed materials with verified citations.
            </p>

            <form onSubmit={handleGenerateQuiz} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Focus Topic (Optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. Backpropagation, Special Relativity, Chapter 3"
                  value={quizTopic}
                  onChange={(e) => setQuizTopic(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Number of Questions
                </label>
                <select
                  value={numQuestions}
                  onChange={(e) => setNumQuestions(Number(e.target.value))}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                >
                  <option value={3}>3 Questions (Quick check)</option>
                  <option value={5}>5 Questions (Standard)</option>
                  <option value={10}>10 Questions (Deep review)</option>
                </select>
              </div>

              <div className="flex justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowGenModal(false)}
                  className="px-4 py-2 text-xs font-medium text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isGenerating}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors flex items-center gap-1.5"
                >
                  {isGenerating ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                  {isGenerating ? "Synthesizing..." : "Generate Quiz"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
