
{{- define "prixpompe.fullname" -}}
{{- printf "%s-%s" .Release.Name .Chart.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/*
Labels de SÉLECTION : minimaux et stables.
Utilisés dans spec.selector (immuable) et dans les selectors des Services.
*/}}
{{- define "prixpompe.selectorLabels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{/*
Labels COMPLETS : ceux de sélection + des informations descriptives.
À mettre dans metadata.labels de toutes les ressources (jamais dans un selector).
*/}}
{{- define "prixpompe.labels" -}}
{{ include "prixpompe.selectorLabels" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
{{- end -}}