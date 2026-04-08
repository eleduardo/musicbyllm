package generator

import (
	"context"
	"fmt"

	"github.com/anthropics/anthropic-sdk-go"
	"github.com/musicbyllm/backend/types"
)

// AnthropicGenerator calls the Anthropic Claude API to generate presets.
type AnthropicGenerator struct {
	client anthropic.Client
	model  anthropic.Model
}

// NewAnthropic creates an AnthropicGenerator. The API key is read from ANTHROPIC_API_KEY env var by the SDK.
func NewAnthropic() *AnthropicGenerator {
	return &AnthropicGenerator{
		client: anthropic.NewClient(),
		model:  anthropic.ModelClaudeHaiku4_5,
	}
}

func (g *AnthropicGenerator) Generate(ctx context.Context, req types.GenerateRequest) (*types.Preset, string, error) {
	prompt := BuildPrompt(req)

	msg, err := g.client.Messages.New(ctx, anthropic.MessageNewParams{
		Model:     g.model,
		MaxTokens: 1024,
		Messages: []anthropic.MessageParam{
			anthropic.NewUserMessage(anthropic.NewTextBlock(prompt)),
		},
	})
	if err != nil {
		return nil, "", fmt.Errorf("anthropic API error: %w", err)
	}

	if len(msg.Content) == 0 {
		return nil, "", fmt.Errorf("empty response from LLM")
	}

	rawText := msg.Content[0].Text
	return ParseResponse(rawText)
}
