import { defineConfig } from 'vitest/config';
import { svelte } from '@sveltejs/vite-plugin-svelte';

export default defineConfig({
	plugins: [svelte()],
	test: {
		include: ['src/**/*.{test,spec}.{js,ts}'],
		globals: true,
		environment: 'jsdom',
		setupFiles: ['src/test-setup.ts'],
	},
	resolve: {
		alias: {
			$lib: '/src/lib',
			'$env/static/public': '/src/test-env.ts',
		},
		conditions: ['browser'],
	},
});
