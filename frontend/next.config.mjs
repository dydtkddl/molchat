/** @type {import('next').NextConfig} */
const nextConfig = {
  basePath: '/molchat',
  reactStrictMode: true,
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || '/molchat',
    NEXT_PUBLIC_WS_URL: process.env.NEXT_PUBLIC_WS_URL || '/molchat',
    NEXT_PUBLIC_APP_NAME: process.env.NEXT_PUBLIC_APP_NAME || 'MolChat',
  },
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://127.0.0.1:8333/api/:path*',
      },
      {
        source: '/health',
        destination: 'http://127.0.0.1:8333/api/v1/health',
      },
    ];
  },
  images: {
    remotePatterns: [
      { protocol: 'https', hostname: 'pubchem.ncbi.nlm.nih.gov' },
      { protocol: 'https', hostname: '*.ebi.ac.uk' },
    ],
  },
};

export default nextConfig;
