'use client';

import { useState, FormEvent } from 'react';

interface SearchBarProps {
  value?: string;
  onChange?: (value: string) => void;
  onSubmit?: (value: string) => void;
  placeholder?: string;
  className?: string;
  autoFocus?: boolean;
  size?: 'default' | 'large';
}

export default function SearchBar({
  value: controlledValue,
  onChange,
  onSubmit,
  placeholder = 'Search declassified documents...',
  className = '',
  autoFocus = false,
  size = 'default',
}: SearchBarProps) {
  const [internalValue, setInternalValue] = useState('');
  const value = controlledValue ?? internalValue;

  const handleChange = (v: string) => {
    if (controlledValue === undefined) setInternalValue(v);
    onChange?.(v);
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (value.trim()) onSubmit?.(value.trim());
  };

  const sizeClasses = size === 'large'
    ? 'py-4 px-6 text-lg'
    : 'py-2.5 px-4 text-sm';

  return (
    <form onSubmit={handleSubmit} className={`relative ${className}`}>
      <div className="absolute left-4 top-1/2 -translate-y-1/2 pointer-events-none">
        <svg
          width={size === 'large' ? 22 : 18}
          height={size === 'large' ? 22 : 18}
          viewBox="0 0 24 24"
          fill="none"
          stroke="var(--text-muted)"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <circle cx="11" cy="11" r="8" />
          <path d="M21 21l-4.35-4.35" />
        </svg>
      </div>
      <input
        type="text"
        value={value}
        onChange={(e) => handleChange(e.target.value)}
        placeholder={placeholder}
        autoFocus={autoFocus}
        className={`glass-input w-full ${sizeClasses} ${size === 'large' ? 'pl-14' : 'pl-11'}`}
      />
    </form>
  );
}
