import os
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

client = InferenceClient(
    provider="auto",
    api_key=os.getenv("HF_TOKEN")
)

respuesta = client.chat.completions.create(
    model=os.getenv("HF_MODEL"),
    messages=[
        {
            "role": "system",
            "content": """
            Eres un especialista en inteligencia de
            negocios y diagnóstico de pymes chilenas.

            Identifica necesidades empresariales y
            recomienda perfiles laborales junior.

            No inventes datos financieros.
            Responde exclusivamente en español.
            """
        },
        {
            "role": "user",
            "content": """
            Una pyme tiene dificultades para gestionar
            sus redes sociales, captar clientes y
            realizar seguimiento de sus ventas.

            Identifica sus necesidades y recomienda
            un perfil laboral adecuado.
            """
        }
    ],
    max_tokens=1000,
    temperature=0.2
)

print(respuesta.choices[0].message.content)