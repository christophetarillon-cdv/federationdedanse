import { NextResponse } from 'next/server';

export async function POST() {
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
    } else if (response.status === 401) {
      return NextResponse.json(
        { error: 'Token GitHub invalide ou expiré - vérifiez les permissions "workflow"' },
        { status: 401 }
      );
    } else if (response.status === 422) {
      const error = await response.json();
      console.error('GitHub API validation error:', error);
      return NextResponse.json(
        { error: 'Erreur validation GitHub - vérifiez que le workflow existe' },
        { status: 422 }
      );
    } else {
      const errorText = await response.text();
      console.error(`GitHub API error (${response.status}):`, errorText);
      return NextResponse.json(
        { error: `Erreur GitHub (${response.status}) - vérifiez votre token GitHub` },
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
