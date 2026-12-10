import js from '@eslint/js';
import globals from 'globals';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['dist/**', 'coverage/**', 'eval/.venv/**', 'eval/cache/**'] },
  js.configs.recommended,
  tseslint.configs.strictTypeChecked,
  tseslint.configs.stylisticTypeChecked,
  {
    languageOptions: {
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
      globals: globals.browser,
    },
    rules: {
      'no-console': ['warn', { allow: ['warn', 'error'] }],
      '@typescript-eslint/explicit-module-boundary-types': 'error',
      '@typescript-eslint/no-explicit-any': 'error',
      // noUncheckedIndexedAccess (tsconfig) makes every array index read T | undefined,
      // including loop-bounded reads like arr[i] or arr[(i + 1) % arr.length] whose
      // safety comes from the loop invariant, not the type system. The geometry and
      // vectorization modules index arrays this way throughout, so a bare `!` there is
      // the idiom, not a smell — the alternative is a `mustGet` helper wrapping the same
      // assertion with no added safety.
      '@typescript-eslint/no-non-null-assertion': 'off',
    },
  },
  {
    files: ['**/*.config.ts'],
    languageOptions: { globals: globals.node },
  },
  {
    // Config and tooling scripts sit outside tsconfig's project, so typed rules have no
    // type information for them and would fail to parse rather than lint.
    files: ['eslint.config.js', 'scripts/**/*.mjs', 'eval/*.mjs'],
    extends: [tseslint.configs.disableTypeChecked],
    languageOptions: { globals: globals.node },
    rules: { 'no-console': 'off' },
  },
);
