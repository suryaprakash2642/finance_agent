"""
LLM Client for Finance AgentV2

Uses OpenRouter API to provide LLM inference for agent reasoning.
Supports multiple models including Mistral, GPT-4, Claude, etc.
"""

import os
import json
import requests
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


@dataclass
class LLMResponse:
    """Response from LLM call."""
    content: str
    model: str
    tokens_used: int
    success: bool
    error: Optional[str] = None


class OpenRouterClient:
    """
    Client for OpenRouter API.
    
    OpenRouter provides unified access to multiple LLM providers
    including Mistral, OpenAI, Anthropic, and more.
    """
    
    BASE_URL = "https://openrouter.ai/api/v1/chat/completions"
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        self.model = model or os.getenv("LLM_MODEL", "mistralai/mistral-7b-instruct")
        
        if not self.api_key:
            raise ValueError("OpenRouter API key not found. Set OPENROUTER_API_KEY in .env")
    
    def chat(
        self, 
        messages: List[Dict[str, str]], 
        temperature: float = 0.7,
        max_tokens: int = 1000,
        json_mode: bool = False
    ) -> LLMResponse:
        """
        Send a chat completion request to OpenRouter.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens in response
            json_mode: If True, expect JSON response
            
        Returns:
            LLMResponse with content, model, tokens, and status
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://finance-agent-v2.local",
            "X-Title": "Finance AgentV2"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        
        try:
            response = requests.post(
                self.BASE_URL,
                headers=headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            tokens = data.get("usage", {}).get("total_tokens", 0)
            
            return LLMResponse(
                content=content,
                model=self.model,
                tokens_used=tokens,
                success=True
            )
            
        except requests.exceptions.RequestException as e:
            return LLMResponse(
                content="",
                model=self.model,
                tokens_used=0,
                success=False,
                error=str(e)
            )
        except (KeyError, IndexError) as e:
            return LLMResponse(
                content="",
                model=self.model,
                tokens_used=0,
                success=False,
                error=f"Invalid response format: {e}"
            )


class AzureOpenAIClient:
    """
    Client for Azure OpenAI API.
    
    Provides access to GPT-4 and other OpenAI models hosted on Azure.
    """
    
    def __init__(self, api_key: Optional[str] = None, endpoint: Optional[str] = None, deployment: Optional[str] = None):
        self.api_key = api_key or os.getenv("AZURE_AI_API_KEY")
        self.endpoint = endpoint or os.getenv("AZURE_AI_ENDPOINT")
        self.deployment = deployment or os.getenv("GPT_4_1_DEPLOYMENT", "gpt-4.1")
        
        if not self.api_key:
            raise ValueError("Azure API key not found. Set AZURE_AI_API_KEY in .env")
        if not self.endpoint:
            raise ValueError("Azure endpoint not found. Set AZURE_AI_ENDPOINT in .env")
        
        # Remove trailing slash from endpoint if present
        self.endpoint = self.endpoint.rstrip('/')
        
        # Construct the full URL for the deployment
        self.base_url = f"{self.endpoint}/openai/deployments/{self.deployment}/chat/completions?api-version=2024-02-15-preview"
    
    @property
    def model(self):
        """Return deployment name as model identifier for compatibility."""
        return self.deployment
    
    def chat(
        self, 
        messages: List[Dict[str, str]], 
        temperature: float = 0.7,
        max_tokens: int = 1000,
        json_mode: bool = False
    ) -> LLMResponse:
        """
        Send a chat completion request to Azure OpenAI.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens in response
            json_mode: If True, expect JSON response
            
        Returns:
            LLMResponse with content, model, tokens, and status
        """
        headers = {
            "api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        payload = {
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        
        try:
            response = requests.post(
                self.base_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            tokens = data.get("usage", {}).get("total_tokens", 0)
            
            return LLMResponse(
                content=content,
                model=self.deployment,
                tokens_used=tokens,
                success=True
            )
        
        except requests.exceptions.RequestException as e:
            return LLMResponse(
                content="",
                model=self.deployment,
                tokens_used=0,
                success=False,
                error=str(e)
            )
        except (KeyError, IndexError) as e:
            return LLMResponse(
                content="",
                model=self.deployment,
                tokens_used=0,
                success=False,
                error=f"Invalid response format: {e}"
            )





class FinanceAgentLLM:
    """
    LLM wrapper specifically for finance agent roles.
    
    Provides role-specific prompts and parsing for:
    - Analyst Agent (hypothesis generation)
    - Critic Agent (hypothesis attacks)
    - Mediator (debate resolution)
    """
    
    def __init__(self, client=None, use_azure: bool = None):
        """
        Initialize Finance Agent LLM.
        
        Args:
            client: Optional pre-configured client (OpenRouterClient or AzureOpenAIClient)
            use_azure: If True, use Azure OpenAI. If False, use OpenRouter. 
                      If None, auto-detect based on environment variables.
        """
        if client is not None:
            self.client = client
        else:
            # Auto-detect provider based on environment variables
            if use_azure is None:
                use_azure = bool(os.getenv("AZURE_AI_API_KEY") and os.getenv("AZURE_AI_ENDPOINT"))
            
            if use_azure:
                print("  🔵 Using Azure OpenAI")
                self.client = AzureOpenAIClient()
            else:
                print("  🟢 Using OpenRouter")
                self.client = OpenRouterClient()
    
    def generate_hypotheses(
        self, 
        facts: Dict[str, float],
        company: str = "Unknown",
        num_hypotheses: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Use LLM to generate financial hypotheses based on facts.
        
        Args:
            facts: Dictionary of metric name -> value
            company: Company name
            num_hypotheses: Number of hypotheses to generate
            
        Returns:
            List of hypothesis dicts with claim, confidence, evidence
        """
        # Format facts for LLM - handle both numeric and string values
        facts_lines = []
        for k, v in facts.items():
            if isinstance(v, (int, float)):
                facts_lines.append(f"- {k}: {v:.4f}")
            else:
                facts_lines.append(f"- {k}: {v}")
        facts_str = "\n".join(facts_lines)
        
        system_prompt = """You are a senior financial analyst specializing in debt and leverage analysis.
Your task is to generate hypotheses about a company's financial health based on key metrics.

For each hypothesis:
1. State a clear, specific claim about the company's financial position
2. Assign a confidence score (0.0-1.0) based on the evidence strength
3. List which metrics support your hypothesis (use the exact metric keys from the METRICS section as evidence)

Focus on:
- Leverage risk (debt-to-equity, debt-to-EBITDA)
- Liquidity concerns (current ratio, quick ratio, cash flow)
- Debt serviceability (interest coverage, OCF-to-debt)
- Growth vs stability trade-offs"""

        user_prompt = f"""Analyze the following financial metrics for {company} and generate {num_hypotheses} hypotheses:

METRICS:
{facts_str}

Respond in JSON format:
{{
  "hypotheses": [
    {{
      "claim": "Your hypothesis statement",
      "confidence": 0.75,
      "evidence": ["metric_key_1", "metric_key_2"],
      "reasoning": "Brief explanation of your reasoning"
    }}
  ]
}}"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        response = self.client.chat(messages, temperature=0.7, json_mode=True)
        
        if not response.success:
            print(f"     ⚠️ LLM Error: {response.error}")
            return self._fallback_hypotheses(facts)
        
        try:
            data = json.loads(response.content)
            return data.get("hypotheses", [])
        except json.JSONDecodeError:
            print(f"     ⚠️ JSON parse error, using fallback")
            return self._fallback_hypotheses(facts)
    
    def refine_hypotheses(
        self,
        hypotheses: List[Dict[str, Any]],
        attacks: List[Dict[str, Any]],
        round_number: int,
        facts: Dict[str, float],
        company: str = "Unknown"
    ) -> List[Dict[str, Any]]:
        """
        Analyst refines hypotheses based on critic attacks.
        
        This implements the multi-turn debate where the analyst
        responds to critique and refines their claims.
        
        Args:
            hypotheses: Previous round's hypotheses
            attacks: Critic's attacks from previous round
            round_number: Current debate round (2 or 3)
            facts: Financial metrics
            company: Company name
            
        Returns:
            List of refined hypothesis dicts with updated claims/confidence
        """
        # Format previous hypotheses
        hyp_str = ""
        for i, hyp in enumerate(hypotheses, 1):
            hyp_str += f"{i}. {hyp.get('claim', 'N/A')} (Confidence: {hyp.get('confidence', 0):.0%})\n"
        
        # Format attacks
        attack_str = ""
        for i, attack in enumerate(attacks, 1):
            attack_str += f"{i}. [{attack.get('severity', 'medium')}] {attack.get('counter_argument', 'N/A')[:150]}...\n"
        
        # Format facts - handle both numeric and string values
        facts_lines = []
        for k, v in facts.items():
            if isinstance(v, (int, float)):
                facts_lines.append(f"- {k}: {v:.4f}")
            else:
                facts_lines.append(f"- {k}: {v}")
        facts_str = "\n".join(facts_lines)
        
        system_prompt = f"""You are a senior financial analyst in round {round_number} of a debate.
The critic has challenged your hypotheses. Your task is to:
1. Consider the validity of each critique
2. Refine your hypotheses based on valid concerns
3. Defend claims where you believe the critique is incorrect
4. Adjust confidence levels appropriately
5. You may withdraw a hypothesis if the critique is too strong
6. When listing 'evidence', use the exact metric keys from the 'KEY METRICS' section.

Be intellectually honest - acknowledge valid critiques and revise accordingly."""

        user_prompt = f"""Round {round_number} of debate for {company}:

YOUR PREVIOUS HYPOTHESES:
{hyp_str}

CRITIC'S ATTACKS:
{attack_str}

KEY METRICS:
{facts_str}

Respond in JSON format with your REFINED hypotheses:
{{
  "hypotheses": [
    {{
      "claim": "Your refined hypothesis statement (may be unchanged, modified, or withdrawn)",
      "confidence": 0.75,
      "evidence": ["metric_key_1", "metric_key_2"],
      "reasoning": "Brief explanation of how you responded to the critique",
      "status": "maintained|refined|withdrawn"
    }}
  ]
}}"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        response = self.client.chat(messages, temperature=0.6, max_tokens=1500, json_mode=True)
        
        if not response.success:
            print(f"     ⚠️ LLM Error refining hypotheses: {response.error}")
            # Return original hypotheses with slightly reduced confidence as fallback
            return self._fallback_refine(hypotheses)
        
        try:
            data = json.loads(response.content)
            return data.get("hypotheses", hypotheses)
        except json.JSONDecodeError:
            print(f"     ⚠️ JSON parse error in refine, using fallback")
            return self._fallback_refine(hypotheses)
    
    def _fallback_refine(self, hypotheses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Fallback: reduce confidence slightly when LLM fails."""
        return [
            {**hyp, "confidence": max(0.3, hyp.get("confidence", 0.5) - 0.1), 
             "reasoning": "Confidence reduced due to critique (FALLBACK)", 
             "status": "refined"}
            for hyp in hypotheses
        ]
    
    def generate_attack(
        self,
        hypothesis: Dict[str, Any],
        facts: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        Use LLM to generate an attack on a hypothesis.
        
        Args:
            hypothesis: The hypothesis to attack
            facts: Available financial metrics
            
        Returns:
            Attack dict with contradiction, severity, evidence
        """
        # Format facts - handle both numeric and string values
        facts_lines = []
        for k, v in facts.items():
            if isinstance(v, (int, float)):
                facts_lines.append(f"- {k}: {v:.4f}")
            else:
                facts_lines.append(f"- {k}: {v}")
        facts_str = "\n".join(facts_lines)
        
        system_prompt = """You are a conservative financial critic. Your role is to challenge financial hypotheses 
by finding weaknesses, alternative interpretations, or missing context.

Be rigorous but fair. Consider:
- Industry benchmarks that may differ
- Temporal factors (trends, seasonality)
- Missing context or data
- Alternative explanations for the metrics"""

        user_prompt = f"""Challenge this hypothesis:

HYPOTHESIS:
- Claim: {hypothesis.get('claim', '')}
- Confidence: {hypothesis.get('confidence', 0)}
- Evidence: {hypothesis.get('evidence', [])}

AVAILABLE METRICS:
{facts_str}

Respond in JSON format:
{{
  "attack": {{
    "contradiction_type": "threshold_disagreement|missing_context|alternative_interpretation|data_quality",
    "severity": "low|medium|high",
    "counter_argument": "Your challenge to the hypothesis",
    "evidence": ["supporting_metrics"],
    "confidence": 0.75
  }}
}}"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        response = self.client.chat(messages, temperature=0.6, json_mode=True)
        
        if not response.success:
            print(f"     ⚠️ LLM Error: {response.error}")
            return self._fallback_attack(hypothesis)
        
        try:
            data = json.loads(response.content)
            return data.get("attack", {})
        except json.JSONDecodeError:
            return self._fallback_attack(hypothesis)
    
    def mediate_resolution(
        self,
        hypothesis: Dict[str, Any],
        attack: Dict[str, Any],
        facts: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        Use LLM to mediate between analyst hypothesis and critic attack.
        
        Args:
            hypothesis: The original hypothesis
            attack: The critic's attack
            facts: Available metrics
            
        Returns:
            Resolution dict with outcome, rationale, convergence
        """
        system_prompt = """You are a neutral debate mediator for financial analysis.
Your role is to synthesize the analyst's hypothesis and the critic's challenge
into a balanced resolution that acknowledges valid points from both sides.

Consider:
- Strength of evidence on each side
- Sector/industry context
- Risk tolerance and materiality
- Areas of genuine uncertainty"""

        user_prompt = f"""Mediate this debate:

ANALYST HYPOTHESIS:
- Claim: {hypothesis.get('claim', '')}
- Confidence: {hypothesis.get('confidence', 0)}

CRITIC ATTACK:
- Challenge: {attack.get('counter_argument', '')}
- Severity: {attack.get('severity', 'medium')}

Respond in JSON format:
{{
  "resolution": {{
    "outcome": "analyst_upheld|critic_upheld|partial_consensus|unresolved",
    "rationale": "Explanation of how you weighed the arguments",
    "convergence_score": 0.75,
    "revised_claim": "Optional refined claim if applicable",
    "revised_confidence": 0.70
  }}
}}"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        response = self.client.chat(messages, temperature=0.5, json_mode=True)
        
        if not response.success:
            print(f"     ⚠️ LLM Error: {response.error}")
            return self._fallback_resolution()
        
        try:
            data = json.loads(response.content)
            return data.get("resolution", {})
        except json.JSONDecodeError:
            return self._fallback_resolution()
    
    def generate_thesis(
        self,
        hypotheses: List[Dict[str, Any]],
        attacks: List[Dict[str, Any]],
        resolution: Dict[str, Any],
        facts: Dict[str, float],
        company: str = "Unknown"
    ) -> Dict[str, str]:
        """
        Use LLM to generate bull/bear thesis from debate results.
        
        Args:
            hypotheses: List of analyst hypotheses
            attacks: List of critic attacks
            resolution: Mediator resolution
            facts: Financial metrics
            company: Company name
            
        Returns:
            Dict with 'bull_thesis' and 'bear_thesis'
        """
        # Format hypotheses
        hyp_str = ""
        for i, hyp in enumerate(hypotheses, 1):
            hyp_str += f"{i}. {hyp.get('claim', 'N/A')} (Confidence: {hyp.get('confidence', 0):.0%})\n"
        
        # Format attacks
        attack_str = ""
        for i, attack in enumerate(attacks, 1):
            attack_str += f"{i}. {attack.get('counter_argument', 'N/A')[:100]}...\n"
        
        # Format facts - handle both numeric and string values
        facts_lines = []
        for k, v in facts.items():
            if isinstance(v, (int, float)):
                facts_lines.append(f"- {k}: {v:.4f}")
            else:
                facts_lines.append(f"- {k}: {v}")
        facts_str = "\n".join(facts_lines)
        
        system_prompt = """You are an executive financial analyst creating investment thesis summaries.
Your task is to synthesize debate results into coherent bull and bear cases.

Guidelines:
- Bull thesis: Focus on positive aspects, growth potential, financial strengths
- Bear thesis: Focus on risks, challenges, concerns raised by critics
- Both should be concise (2-3 sentences each)
- Use specific metrics and reasoning from the debate
- Be balanced and evidence-based"""

        user_prompt = f"""Based on the following financial analysis debate for {company}, generate bull and bear thesis summaries:

ANALYST HYPOTHESES:
{hyp_str}

CRITIC CHALLENGES:
{attack_str}

MEDIATOR RESOLUTION:
{resolution.get('rationale', 'No resolution')}

KEY METRICS:
{facts_str}

Respond in JSON format:
{{
  "bull_thesis": "Concise bull case based on positive hypotheses and strengths",
  "bear_thesis": "Concise bear case based on critic challenges and risks"
}}"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        response = self.client.chat(messages, temperature=0.5, max_tokens=500, json_mode=True)
        
        if not response.success:
            print(f"     ⚠️ LLM Error generating thesis: {response.error}")
            return self._fallback_thesis(hypotheses, attacks, facts)
        
        try:
            data = json.loads(response.content)
            thesis = data.get("thesis", data)  # Handle different response formats
            
            # Ensure keys exist
            if "bull_thesis" not in thesis or "bear_thesis" not in thesis:
                # Try alternate keys
                bull = thesis.get("bull_thesis") or thesis.get("bull") or thesis.get("bull_case")
                bear = thesis.get("bear_thesis") or thesis.get("bear") or thesis.get("bear_case")
                
                if bull and bear:
                    return {"bull_thesis": bull, "bear_thesis": bear}
                else:
                    return self._fallback_thesis(hypotheses, attacks, facts)
            
            return thesis
        except json.JSONDecodeError:
            print(f"     ⚠️ JSON parse error generating thesis, using fallback")
            return self._fallback_thesis(hypotheses, attacks, facts)
    
    # Fallback methods for when LLM fails
    def _fallback_thesis(
        self, 
        hypotheses: List[Dict[str, Any]], 
        attacks: List[Dict[str, Any]],
        facts: Dict[str, float]
    ) -> Dict[str, str]:
        """Fallback thesis generation when LLM fails."""
        # Extract highest confidence hypothesis for bull case
        bull_hyp = max(hypotheses, key=lambda h: h.get("confidence", 0)) if hypotheses else {}
        bull_thesis = f"BULL THESIS (FALLBACK): {bull_hyp.get('claim', 'Limited positive catalysts identified')}"
        
        # Extract attack for bear case
        bear_attack = attacks[0] if attacks else {}
        bear_thesis = f"BEAR THESIS (FALLBACK): {bear_attack.get('counter_argument', 'No major risk factors identified')}"
        
        return {
            "bull_thesis": bull_thesis,
            "bear_thesis": bear_thesis
        }
    
    # Fallback methods for when LLM fails
    def _fallback_hypotheses(self, facts: Dict[str, float]) -> List[Dict[str, Any]]:
        """Rule-based fallback for hypothesis generation."""
        hypotheses = []
        
        de = facts.get("debt_to_equity", 0)
        if de > 3:
            hypotheses.append({
                "claim": f"High debt-to-equity ratio ({de:.2f}x) indicates significant leverage risk",
                "confidence": 0.85,
                "evidence": ["debt_to_equity"],
                "reasoning": "D/E exceeds 3.0x threshold (FALLBACK)"
            })
        elif de > 1:
            hypotheses.append({
                "claim": f"Moderate debt-to-equity ratio ({de:.2f}x) shows manageable leverage",
                "confidence": 0.70,
                "evidence": ["debt_to_equity"],
                "reasoning": "D/E between 1.0x and 3.0x (FALLBACK)"
            })
        
        ocf = facts.get("operating_cash_flow", 0)
        if ocf < 0:
            hypotheses.append({
                "claim": f"Negative operating cash flow ({ocf:.0f}) signals liquidity stress",
                "confidence": 0.80,
                "evidence": ["operating_cash_flow"],
                "reasoning": "Negative OCF indicates cash burn (FALLBACK)"
            })
        
        icr = facts.get("interest_coverage", 0)
        if icr < 4:
            hypotheses.append({
                "claim": f"Interest coverage of {icr:.2f}x is borderline for debt service",
                "confidence": 0.70,
                "evidence": ["interest_coverage"],
                "reasoning": "ICR below 4.0x threshold (FALLBACK)"
            })
        
        return hypotheses[:3]
    
    def _fallback_attack(self, hypothesis: Dict[str, Any]) -> Dict[str, Any]:
        """Rule-based fallback for attack generation."""
        return {
            "contradiction_type": "threshold_disagreement",
            "severity": "medium",
            "counter_argument": "Industry benchmarks may differ from assumed thresholds (FALLBACK)",
            "evidence": ["industry_benchmark"],
            "confidence": 0.70
        }
    
    def _fallback_resolution(self) -> Dict[str, Any]:
        """Rule-based fallback for resolution."""
        return {
            "outcome": "partial_consensus",
            "rationale": "Both sides raise valid points; resolved with sector context (FALLBACK)",
            "convergence_score": 0.70,
            "revised_confidence": 0.70
        }


def test_client():
    """Test the LLM client."""
    print("Testing OpenRouter LLM Client...")
    
    try:
        client = OpenRouterClient()
        print(f"✅ Client initialized with model: {client.model}")
        
        # Test simple completion
        response = client.chat([
            {"role": "user", "content": "What is 2+2? Reply with just the number."}
        ], max_tokens=10)
        
        if response.success:
            print(f"✅ LLM Response: {response.content.strip()}")
            print(f"   Tokens used: {response.tokens_used}")
        else:
            print(f"❌ LLM Error: {response.error}")
            
    except Exception as e:
        print(f"❌ Client Error: {e}")


if __name__ == "__main__":
    test_client()
