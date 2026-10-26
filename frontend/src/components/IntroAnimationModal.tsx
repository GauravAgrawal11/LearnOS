"use client";

import React, { useEffect, useRef, useState } from "react";
import Image from "next/image";
import { Volume2, VolumeX, ArrowRight, Sparkles } from "lucide-react";

interface IntroAnimationModalProps {
  forceShow?: boolean;
  onClose?: () => void;
}

export function IntroAnimationModal({ forceShow = false, onClose }: IntroAnimationModalProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [isMuted, setIsMuted] = useState(true);
  const [progress, setProgress] = useState(0);
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (forceShow) {
      setIsOpen(true);
      return;
    }
    const hasSeen = sessionStorage.getItem("learnos_intro_seen");
    if (!hasSeen) {
      setIsOpen(true);
      sessionStorage.setItem("learnos_intro_seen", "true");
    }
  }, [forceShow]);

  const handleDismiss = () => {
    setIsOpen(false);
    if (videoRef.current) {
      videoRef.current.pause();
    }
    if (onClose) onClose();
  };

  const handleTimeUpdate = () => {
    if (videoRef.current) {
      const p = (videoRef.current.currentTime / (videoRef.current.duration || 1)) * 100;
      setProgress(p);
    }
  };

  const toggleMute = () => {
    if (videoRef.current) {
      videoRef.current.muted = !isMuted;
      setIsMuted(!isMuted);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4 animate-fade-in">
      <div className="relative w-full max-w-4xl bg-[#12171D] border border-rule-dark rounded-2xl shadow-2xl overflow-hidden flex flex-col">
        {/* Header bar */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-rule-dark bg-[#1A212A]">
          <div className="flex items-center gap-3">
            <div className="relative w-8 h-8 rounded-lg overflow-hidden border border-lagoon/40 shadow-sm">
              <Image
                src="/learnos_logo.png"
                alt="LearnOS Mascot"
                fill
                className="object-cover"
                priority
              />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-white tracking-tight flex items-center gap-2">
                <span>LearnOS</span>
                <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-lagoon/20 text-lagoon-light border border-lagoon/30">
                  Local-First
                </span>
              </h2>
              <p className="text-xs text-slate-400">Personal AI Learning Desk & Evidence Engine</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={toggleMute}
              className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
              title={isMuted ? "Unmute audio" : "Mute audio"}
            >
              {isMuted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4 text-lagoon-light" />}
            </button>
            <button
              onClick={handleDismiss}
              className="px-3.5 py-1.5 text-xs font-medium rounded-lg bg-lagoon hover:bg-lagoon-hover text-white transition-all flex items-center gap-1.5 cursor-pointer shadow-md"
            >
              <span>Enter Workspace</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Video Player */}
        <div className="relative aspect-video bg-black flex items-center justify-center overflow-hidden">
          <video
            ref={videoRef}
            src="/learnos_intro.mp4"
            autoPlay
            playsInline
            muted={isMuted}
            onTimeUpdate={handleTimeUpdate}
            onEnded={handleDismiss}
            className="w-full h-full object-contain"
          />

          {/* Video progress indicator line */}
          <div className="absolute bottom-0 left-0 right-0 h-1 bg-slate-800">
            <div
              className="h-full bg-lagoon transition-all duration-100 ease-linear"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>

        {/* Footer banner */}
        <div className="px-6 py-4 bg-[#151B22] flex items-center justify-between text-xs text-slate-400">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-amber-400" />
            <span>Chat with verified citations, mind-maps, quizzes & spaced repetition</span>
          </div>
          <span className="font-mono text-slate-500">127.0.0.1:8000 · Single-User</span>
        </div>
      </div>
    </div>
  );
}
