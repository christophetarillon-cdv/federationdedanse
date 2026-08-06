import { NextRequest, NextResponse } from 'next/server';

export async function POST(request: NextRequest) {
  try {
    const githubToken = process.env.GITHUB_TOKEN;
    const owner = 'christophetarillon-cdv';
    const repo = 'federationdedanse';
    const workflowId = 'update-structures.yml';

    if (!githubToken) {
      return NextResponse.json(
        { error: 'GitHub token not configured' },
        { status: 500 }
      );
    }

    // Déclencher le workflow GitHub Actions
    const response = await fetch(
      `https://api.github.com/repos/${owner}/${repo}/actions/workflows/${workflowId}/dispatches`,
      {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${githubToken}`,
          'Accept': 'application/vnd.github.v3+json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          ref: 'main',
        }),
      }
    );

    if (response.status === 204) {
      return NextResponse.json({
        success: true,
        message: 'Scraping workflow déclenché avec succès',
        link: `https://github.com/${owner}/${repo}/actions/workflows/${workflowId}`,
      });
    } else if (response.status === 404) {
      return NextResponse.json(
        { error: 'Workflow not found' },
        { status: 404 }
      );
    } else {
      const error = await response.text();
      console.error('GitHub API error:', error);
      return NextResponse.json(
        { error: 'Failed to trigger workflow', details: error },
        { status: response.status }
      );
    }
  } catch (error) {
    console.error('Error triggering scraping:', error);
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    );
  }
}
