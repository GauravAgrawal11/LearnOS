'use client';

import React, { useState, useEffect } from 'react';
import {
  HelpCircle,
  CheckCircle2,
  XCircle,
  Award,
  RotateCcw,
  Sparkles,
  ChevronRight,
  ChevronLeft,
  Check,
  BookOpen,
  Send,
  Flame,
} from 'lucide-react';
import { apiFetch } from '../../features/apiClient';

export interface QuizQuestionItem {
  id: string;
  question: string;
  options: string[];
  correct_option_index: number;
  explanation: string;
  citation: string;
}

export interface QuizAttemptResponse {
  id: string;
  quiz_id: string;
  score: number;
  max_score: number;
  percentage: number;
  details: Record<
    string,
    {
      question: string;
      chosen_index: number | null;
      correct_index: number;
      is_correct: boolean;
      explanation: string;
      citation: string;
    }
  >;
  created_at: string;
}

interface InteractiveQuizPlayerProps {
  quizId: string;
  title: string;
  questions: QuizQuestionItem[];
  origin?: string;
  createdAt?: string;
  onAttemptCompleted?: (score: number, maxScore: number) => void;
}

export function InteractiveQuizPlayer({
  quizId,
  title,
  questions,
  origin,
  createdAt,
  onAttemptCompleted,
}: InteractiveQuizPlayerProps) {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [selectedAnswers, setSelectedAnswers] = useState<Record<string, number>>({});
  const [submittedAnswers, setSubmittedAnswers] = useState<Record<string, boolean>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [attemptResult, setAttemptResult] = useState<QuizAttemptResponse | null>(null);
  const [viewMode, setViewMode] = useState<'single' | 'all'>('single');

  if (!questions || questions.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-12 text-center text-text-muted space-y-3">
        <HelpCircle className="w-10 h-10 text-accent/50 animate-pulse" />
        <p className="text-sm font-medium text-text">No questions found in this quiz.</p>
        <p className="text-xs">Try generating a new quiz using the Create menu.</p>
      </div>
    );
  }

  const currentQ = questions[currentIndex];
  const totalQuestions = questions.length;
  const answeredCount = Object.keys(selectedAnswers).length;
  const isCurrentAnswered = selectedAnswers[currentQ.id] !== undefined;

  // Real-time calculation of correct answers
  const correctCount = questions.reduce((acc, q) => {
    const chosen = selectedAnswers[q.id];
    return chosen === q.correct_option_index ? acc + 1 : acc;
  }, 0);

  const handleSelectOption = (questionId: string, optionIndex: number) => {
    // If already answered this question in instant-feedback mode, allow changing only before final submit
    if (attemptResult) return;

    setSelectedAnswers((prev) => ({
      ...prev,
      [questionId]: optionIndex,
    }));

    setSubmittedAnswers((prev) => ({
      ...prev,
      [questionId]: true,
    }));
  };

  const handleFinalSubmit = async () => {
    if (!quizId) return;
    setIsSubmitting(true);
    try {
      const res = await apiFetch<QuizAttemptResponse>(`/quizzes/${quizId}/attempts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ selected_answers: selectedAnswers }),
      });
      setAttemptResult(res);
      if (onAttemptCompleted) {
        onAttemptCompleted(res.score, res.max_score);
      }
    } catch {
      // Fallback local scoring if offline
      const score = correctCount;
      const percentage = (score / totalQuestions) * 100;
      setAttemptResult({
        id: `local-${Date.now()}`,
        quiz_id: quizId,
        score,
        max_score: totalQuestions,
        percentage,
        details: {},
        created_at: new Date().toISOString(),
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRetake = () => {
    setSelectedAnswers({});
    setSubmittedAnswers({});
    setAttemptResult(null);
    setCurrentIndex(0);
  };

  const optionLetters = ['A', 'B', 'C', 'D', 'E', 'F'];

  return (
    <div className="w-full max-w-3xl mx-auto flex flex-col space-y-6">
      {/* Quiz Header & Metadata */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-border">
        <div>
          <div className="flex items-center gap-2">
            <span className="p-1 rounded-md bg-accent/10 text-accent">
              <HelpCircle className="w-4 h-4" />
            </span>
            <h1 className="text-lg font-bold text-text tracking-tight">{title}</h1>
          </div>
          <div className="flex items-center gap-2 mt-1.5 text-xs text-text-muted">
            {origin && (
              <span className="px-2 py-0.5 rounded-full bg-surface-2 border border-border text-[11px] font-medium text-text">
                {origin}
              </span>
            )}
            <span>•</span>
            <span>{totalQuestions} Questions</span>
            {createdAt && (
              <>
                <span>•</span>
                <span>Created {new Date(createdAt).toLocaleDateString()}</span>
              </>
            )}
          </div>
        </div>

        {/* Progress & Live Score Pill */}
        <div className="flex items-center gap-3 shrink-0">
          <div className="text-right">
            <div className="text-xs font-semibold text-text">
              {answeredCount}/{totalQuestions} Answered
            </div>
            <div className="text-[11px] text-text-muted">
              {answeredCount > 0 ? (
                <span className="text-accent font-medium">
                  {correctCount} Correct ({Math.round((correctCount / totalQuestions) * 100)}%)
                </span>
              ) : (
                'Select an option to test'
              )}
            </div>
          </div>

          <button
            type="button"
            onClick={handleRetake}
            className="p-2 rounded-lg border border-border bg-surface hover:bg-surface-2 text-text-muted hover:text-text transition"
            title="Reset & Retake Quiz"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Progress Bar */}
      <div className="w-full h-1.5 bg-surface-2 rounded-full overflow-hidden">
        <div
          className="h-full bg-accent transition-all duration-300 ease-out"
          style={{ width: `${(answeredCount / totalQuestions) * 100}%` }}
        />
      </div>

      {/* Final Results Banner if finished */}
      {attemptResult && (
        <div className="p-5 rounded-2xl border border-accent/40 bg-accent/10 flex flex-col sm:flex-row items-center justify-between gap-4 animate-in fade-in duration-300">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-xl bg-accent text-accent-contrast flex items-center justify-center font-bold text-lg shadow-lg">
              {Math.round(attemptResult.percentage)}%
            </div>
            <div>
              <h3 className="text-sm font-bold text-text flex items-center gap-1.5">
                <Award className="w-4 h-4 text-accent" />
                {attemptResult.percentage >= 80
                  ? 'Mastery Level Achieved!'
                  : attemptResult.percentage >= 60
                  ? 'Great Effort! Solid Understanding'
                  : 'Review Recommended'}
              </h3>
              <p className="text-xs text-text-muted mt-0.5">
                You scored {attemptResult.score} out of {attemptResult.max_score} questions correctly.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleRetake}
              className="px-3.5 py-1.5 rounded-lg border border-border bg-surface hover:bg-surface-2 text-xs font-semibold text-text flex items-center gap-1.5 transition"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Retake Quiz</span>
            </button>
          </div>
        </div>
      )}

      {/* Main Interactive Question Card */}
      <div className="p-6 rounded-2xl border border-border bg-surface-2 space-y-6 shadow-sm">
        {/* Question Header */}
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-1 rounded-md bg-surface border border-border text-xs font-mono font-bold text-accent">
              Q{currentIndex + 1} of {totalQuestions}
            </span>
          </div>

          {/* Quick jump navigation dots */}
          <div className="flex items-center gap-1">
            {questions.map((q, idx) => {
              const isAnswered = selectedAnswers[q.id] !== undefined;
              const isCorrect = selectedAnswers[q.id] === q.correct_option_index;
              const isCurrent = idx === currentIndex;

              let dotClass = 'bg-surface border-border text-text-muted';
              if (isAnswered) {
                dotClass = isCorrect
                  ? 'bg-emerald-500/20 border-emerald-500 text-emerald-400 font-bold'
                  : 'bg-rose-500/20 border-rose-500 text-rose-400 font-bold';
              }
              if (isCurrent) {
                dotClass += ' ring-2 ring-accent';
              }

              return (
                <button
                  key={q.id}
                  type="button"
                  onClick={() => setCurrentIndex(idx)}
                  className={`w-6 h-6 rounded-md border text-[10px] flex items-center justify-center transition ${dotClass}`}
                  title={`Go to Question ${idx + 1}`}
                >
                  {idx + 1}
                </button>
              );
            })}
          </div>
        </div>

        {/* Question Prompt */}
        <h2 className="text-base sm:text-lg font-semibold text-text leading-snug">
          {currentQ.question}
        </h2>

        {/* Options List */}
        <div className="space-y-2.5">
          {currentQ.options.map((option, optIdx) => {
            const isSelected = selectedAnswers[currentQ.id] === optIdx;
            const hasChosen = selectedAnswers[currentQ.id] !== undefined;
            const isCorrectOption = optIdx === currentQ.correct_option_index;

            // Compute visual styling based on instant right/wrong state
            let containerStyle =
              'border-border bg-surface hover:bg-surface-3 text-text cursor-pointer';
            let badgeStyle = 'bg-surface-2 text-text-muted border-border';
            let icon = null;
            let statusText = null;

            if (hasChosen) {
              if (isSelected && isCorrectOption) {
                // User picked correct answer!
                containerStyle =
                  'border-emerald-500 bg-emerald-950/40 text-emerald-200 ring-1 ring-emerald-500/50 shadow-sm';
                badgeStyle = 'bg-emerald-500 text-black font-bold';
                icon = <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0" />;
                statusText = (
                  <span className="text-[11px] font-bold text-emerald-400 uppercase tracking-wider ml-auto">
                    ✓ Correct
                  </span>
                );
              } else if (isSelected && !isCorrectOption) {
                // User picked wrong answer!
                containerStyle =
                  'border-rose-500 bg-rose-950/40 text-rose-200 ring-1 ring-rose-500/50 shadow-sm';
                badgeStyle = 'bg-rose-500 text-white font-bold';
                icon = <XCircle className="w-5 h-5 text-rose-400 shrink-0" />;
                statusText = (
                  <span className="text-[11px] font-bold text-rose-400 uppercase tracking-wider ml-auto">
                    ✗ Wrong
                  </span>
                );
              } else if (!isSelected && isCorrectOption) {
                // Reveal the true correct answer when user made a mistake!
                containerStyle =
                  'border-emerald-500/70 bg-emerald-950/20 text-emerald-300 border-dashed';
                badgeStyle = 'bg-emerald-600/30 text-emerald-300 border-emerald-500/50 font-bold';
                icon = <Check className="w-4 h-4 text-emerald-400 shrink-0" />;
                statusText = (
                  <span className="text-[11px] font-medium text-emerald-400/90 ml-auto">
                    Correct Answer
                  </span>
                );
              } else {
                containerStyle = 'border-border/60 opacity-60 bg-surface/50 text-text-muted';
              }
            }

            return (
              <button
                key={optIdx}
                type="button"
                onClick={() => handleSelectOption(currentQ.id, optIdx)}
                className={`w-full text-left p-3.5 rounded-xl border flex items-center gap-3 transition-all duration-150 ${containerStyle}`}
              >
                {/* Letter pill: A, B, C, D */}
                <span
                  className={`w-7 h-7 rounded-lg border text-xs flex items-center justify-center shrink-0 font-mono transition ${badgeStyle}`}
                >
                  {optionLetters[optIdx] || optIdx + 1}
                </span>

                {/* Option text */}
                <span className="text-xs sm:text-sm font-medium leading-relaxed flex-1">
                  {option}
                </span>

                {/* Feedback icon and label */}
                {icon}
                {statusText}
              </button>
            );
          })}
        </div>

        {/* Immediate Explanation Box when user answers */}
        {isCurrentAnswered && (
          <div
            className={`p-4 rounded-xl border text-xs space-y-2 transition-all duration-200 ${
              selectedAnswers[currentQ.id] === currentQ.correct_option_index
                ? 'bg-emerald-950/20 border-emerald-500/40 text-emerald-100'
                : 'bg-rose-950/20 border-rose-500/40 text-rose-100'
            }`}
          >
            <div className="flex items-center gap-2 font-semibold text-text">
              <Sparkles className="w-4 h-4 text-accent shrink-0" />
              <span>Explanation & Grounding</span>
              {currentQ.citation && (
                <span className="ml-auto px-2 py-0.5 rounded bg-surface border border-border text-[10px] text-text-muted font-mono">
                  {currentQ.citation}
                </span>
              )}
            </div>
            <p className="leading-relaxed text-text-muted">
              {currentQ.explanation || 'Directly derived from the referenced study materials.'}
            </p>
          </div>
        )}

        {/* Navigation Bottom Controls */}
        <div className="flex items-center justify-between pt-3 border-t border-border">
          <button
            type="button"
            disabled={currentIndex === 0}
            onClick={() => setCurrentIndex((prev) => Math.max(0, prev - 1))}
            className="px-3.5 py-2 rounded-lg border border-border bg-surface hover:bg-surface-3 text-xs font-medium text-text disabled:opacity-40 disabled:pointer-events-none flex items-center gap-1.5 transition"
          >
            <ChevronLeft className="w-4 h-4" />
            <span>Previous</span>
          </button>

          <div className="flex items-center gap-2">
            {currentIndex < totalQuestions - 1 ? (
              <button
                type="button"
                onClick={() => setCurrentIndex((prev) => Math.min(totalQuestions - 1, prev + 1))}
                className="px-4 py-2 rounded-lg bg-accent text-accent-contrast text-xs font-semibold hover:brightness-110 flex items-center gap-1.5 transition shadow-sm"
              >
                <span>Next Question</span>
                <ChevronRight className="w-4 h-4" />
              </button>
            ) : (
              <button
                type="button"
                onClick={handleFinalSubmit}
                disabled={isSubmitting || answeredCount === 0}
                className="px-4 py-2 rounded-lg bg-accent text-accent-contrast text-xs font-semibold hover:brightness-110 flex items-center gap-1.5 transition shadow-sm disabled:opacity-50"
              >
                <Send className="w-3.5 h-3.5" />
                <span>{isSubmitting ? 'Submitting...' : 'Complete & Save Attempt'}</span>
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
