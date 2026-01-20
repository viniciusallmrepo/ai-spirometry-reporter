# AI Spirometry Reporter

Sistema de interpretacao de espirometria e geracao automatica de laudos medicos com inteligencia artificial, seguindo as diretrizes ATS/ERS 2022 e valores de referencia GLI-2012.

## Funcionalidades

- **Analise automatica de espirometria**: Interpreta dados de espirometria e classifica padroes ventilatorios
- **Valores de referencia GLI-2012**: Calcula valores preditos e LLN usando equacoes de referencia globais
- **Diretrizes ATS/ERS 2022**: Classificacao de gravidade e avaliacao de resposta ao broncodilatador
- **Geracao de laudos**: Cria laudos completos em portugues brasileiro
- **Suporte a multiplos formatos**: Aceita dados JSON, PDF e entrada manual
- **Interface web completa**: Frontend para uso standalone
- **API REST**: Para integracao com outros sistemas

## Instalacao Rapida

### Opcao 1: Docker (Recomendado para Standalone)

A forma mais facil de rodar o sistema:

```bash
# Clone o repositorio
git clone https://github.com/seu-usuario/ai-spirometry-reporter.git
cd ai-spirometry-reporter

# Inicie com Docker Compose
docker-compose up -d

# Acesse em http://localhost:8000
```

### Opcao 2: Instalacao Local

```bash
# Clone o repositorio
git clone https://github.com/seu-usuario/ai-spirometry-reporter.git
cd ai-spirometry-reporter

# Crie ambiente virtual
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# ou: .venv\Scripts\activate  # Windows

# Instale dependencias
pip install -r requirements.txt

# Inicie o servidor
uvicorn src.main:app --reload --port 8000
```

Acesse http://localhost:8000 para usar a interface web.

## Configuracao

### Configuracao pela Interface Web

1. Acesse http://localhost:8000/static/settings.html
2. Configure sua chave da API OpenAI (obtenha em [platform.openai.com](https://platform.openai.com/api-keys))
3. Preencha os dados da sua instituicao
4. Pronto para usar!

### Configuracao via Arquivo .env

Copie o arquivo de exemplo e edite:

```bash
cp .env.example .env
```

Variaveis disponiveis:

```env
# Aplicacao
APP_NAME="AI Spirometry Reporter"
DEBUG=false

# Banco de dados (SQLite por padrao)
DATABASE_URL=sqlite+aiosqlite:///data/spirometry.db

# Para usar PostgreSQL:
# DATABASE_URL=postgresql+asyncpg://user:pass@host/dbname

# OpenAI (opcional - pode configurar pela interface web)
OPENAI_API_KEY=sk-sua-chave-aqui
OPENAI_MODEL=gpt-4o-mini
```

## Uso

### Interface Web

1. Acesse http://localhost:8000
2. Escolha entre entrada manual ou upload de PDF
3. Preencha os dados do paciente e da espirometria
4. Clique em "Gerar Laudo"

### API REST

#### Analisar espirometria

```bash
curl -X POST http://localhost:8000/spirometry/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "patient": {
      "name": "Joao Silva",
      "age": 45,
      "sex": "M",
      "height_cm": 175
    },
    "values": {
      "fvc": 4.20,
      "fev1": 3.50
    }
  }'
```

#### Gerar laudo em texto

```bash
curl -X POST http://localhost:8000/spirometry/report/text \
  -H "Content-Type: application/json" \
  -d '{ ... mesmo JSON acima ... }'
```

#### Upload de PDF

```bash
curl -X POST http://localhost:8000/spirometry/upload-pdf \
  -F "file=@espirometria.pdf"
```

### Documentacao da API

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Integracao como SDK

Para integrar em seu proprio aplicativo:

### Instalacao como pacote Python

```bash
pip install git+https://github.com/seu-usuario/ai-spirometry-reporter.git
```

### Uso em codigo Python

```python
from src.calculators.gli_2012 import GLI2012Calculator
from src.classifiers.pattern import PatternClassifier
from src.classifiers.severity import SeverityClassifier
from src.schemas.spirometry import SpirometryInput, PatientData, SpirometryValues

# Dados do paciente
patient = PatientData(
    name="Joao Silva",
    age=45,
    sex="M",
    height_cm=175
)

# Valores da espirometria
values = SpirometryValues(
    fvc=4.20,
    fev1=3.50
)

# Calcular valores de referencia GLI-2012
calculator = GLI2012Calculator()
predicted = calculator.calculate_predicted(patient.age, patient.height_cm, patient.sex)

# Classificar padrao ventilatorio
pattern_classifier = PatternClassifier()
pattern = pattern_classifier.classify(values, predicted)

# Classificar gravidade (se houver disturbio)
severity_classifier = SeverityClassifier()
severity = severity_classifier.classify(pattern, values, predicted)

print(f"Padrao: {pattern}")
print(f"Gravidade: {severity}")
```

## Diretrizes Medicas

### Equacoes de Referencia

O sistema usa GLI-2012 (Global Lung Function Initiative) para calcular:
- Valores preditos para FVC, FEV1, FEV1/FVC
- LLN (Limite Inferior da Normalidade)
- z-scores

### Padroes Ventilatorios (Baseado no LLN)

| Padrao | Criterio |
|--------|----------|
| Normal | FEV1/FVC >= LLN E FVC >= LLN |
| Obstrutivo | FEV1/FVC < LLN |
| Restritivo | FVC < LLN E FEV1/FVC >= LLN |
| Misto | FVC < LLN E FEV1/FVC < LLN |

### Classificacao de Gravidade (FEV1 % predito)

| Gravidade | FEV1 % Predito |
|-----------|----------------|
| Leve | >= 70% |
| Moderado | 60-69% |
| Moderadamente grave | 50-59% |
| Grave | 35-49% |
| Muito grave | < 35% |

### Resposta ao Broncodilatador

Positiva quando AMBOS os criterios sao atendidos:
- Aumento absoluto >= 200 mL no FEV1
- Aumento relativo >= 12% em relacao ao FEV1 basal

## Estrutura do Projeto

```
ai-spirometry-reporter/
├── src/
│   ├── main.py              # Aplicacao FastAPI
│   ├── config.py            # Configuracoes
│   ├── schemas/             # Modelos Pydantic
│   ├── calculators/         # Calculos GLI-2012
│   ├── classifiers/         # Classificacao de padroes
│   ├── extractors/          # Extracao de PDF
│   ├── generators/          # Geracao de laudos
│   ├── routers/             # Endpoints da API
│   ├── static/              # Interface web
│   └── database/            # Modelos do banco
├── tests/                   # Testes
├── data/                    # Dados (GLI coefficients)
├── Dockerfile               # Build Docker
├── docker-compose.yml       # Deploy com Docker
└── requirements.txt         # Dependencias Python
```

## Desenvolvimento

```bash
# Instalar dependencias de desenvolvimento
pip install -r requirements.txt

# Executar testes
pytest

# Type checking
mypy src/

# Linting
ruff check .

# Formatacao
ruff format .
```

## Deploy em Producao

### Com Docker

```bash
# Build da imagem
docker build -t ai-spirometry-reporter .

# Executar
docker run -d -p 8000:8000 \
  -v spirometry_data:/app/data \
  -e OPENAI_API_KEY=sk-sua-chave \
  ai-spirometry-reporter
```

### Com PostgreSQL

Para ambientes de producao com multiplos usuarios, recomenda-se PostgreSQL:

1. Descomente a secao do PostgreSQL no `docker-compose.yml`
2. Atualize a variavel `DATABASE_URL`:

```env
DATABASE_URL=postgresql+asyncpg://spirometry:senha@postgres/spirometry
```

## Licenca

MIT

## Aviso Importante

Este sistema e uma ferramenta de apoio ao diagnostico. **Todos os laudos gerados DEVEM ser revisados e validados por um medico qualificado (preferencialmente pneumologista) antes do uso clinico.** O sistema destina-se a auxiliar profissionais medicos, nao a substitui-los.
