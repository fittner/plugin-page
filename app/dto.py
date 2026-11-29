"""DTOs der LeTTo-Plugin-Schnittstelle (Feldnamen entsprechen den Java-Klassen in at.letto.plugins.dto)."""

from enum import IntEnum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class Base(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class JavascriptLibrary(Base):
    library: Optional[str] = None
    name: Optional[str] = None
    globalName: Optional[str] = None
    local: Optional[str] = "LOCAL"
    js_code: Optional[str] = ""


class PluginGeneralInfo(Base):
    typ: Optional[str] = ""
    version: Optional[str] = "1.0"
    wikiHelp: Optional[str] = "Plugins"
    helpUrl: Optional[str] = ""
    help: Optional[str] = ""
    defaultPluginConfig: bool = False
    math: bool = False
    pluginType: Optional[str] = "page.PluginPage"
    initPluginJS: Optional[str] = ""
    javaScript: bool = True
    javascriptLibraries: Optional[List[JavascriptLibrary]] = Field(default_factory=list)
    javascriptLibrariesLocal: Optional[List[JavascriptLibrary]] = Field(default_factory=list)
    inputElement: Optional[str] = "JAVASCRIPT"
    cacheable: bool = True
    useVars: bool = True
    useCVars: bool = True
    useVarsMaxima: bool = True
    useMVars: bool = True
    pluginServiceURL: Optional[str] = ""


class PluginGeneralInfoList(Base):
    pluginInfos: Optional[List[PluginGeneralInfo]] = Field(default_factory=list)


class ImageInfoDto(Base):
    version: Optional[str] = ""
    pluginType: Optional[str] = ""
    filename: Optional[str] = ""
    url: Optional[str] = ""
    width: int = 0
    height: int = 0
    unit: Optional[str] = "none"
    imageWidth: int = 100
    style: Optional[str] = ""
    alternate: Optional[str] = "plugin image"
    title: Optional[str] = ""
    lifetime: int = 0


class ImageBase64Dto(Base):
    base64Image: Optional[str] = None
    imageInfoDto: Optional[ImageInfoDto] = None
    error: Optional[str] = None


class CalcErgebnisDto(Base):
    string: Optional[str] = None
    json_value: Optional[str] = Field(default=None, alias="json")
    type: Optional[str] = "STRING"


class ToleranzDto(Base):
    toleranz: float = 1e-10
    mode: Optional[str] = "RELATIV"


class VarDto(Base):
    calcErgebnisDto: Optional[CalcErgebnisDto] = None
    ze: Optional[str] = None
    cp: Optional[Dict[str, Any]] = None


class VarHashDto(Base):
    vars: Optional[Dict[str, VarDto]] = Field(default_factory=dict)


class PluginSubQuestionDto(Base):
    name: Optional[str] = None
    points: float = 0.0


class PluginQuestionDto(Base):
    id: int = 0
    name: Optional[str] = None
    maximaDefs: Optional[str] = None
    moodlemac: Optional[str] = None
    points: float = 0.0
    subQuestions: Optional[List[PluginSubQuestionDto]] = Field(default_factory=list)
    maxima: Optional[str] = None
    images: Optional[List[str]] = Field(default_factory=list)
    imagesContent: Optional[List[str]] = Field(default_factory=list)
    dsNr: int = 0
    vars: Optional[VarHashDto] = None
    cvars: Optional[VarHashDto] = None
    varsMaxima: Optional[VarHashDto] = None
    mvars: Optional[VarHashDto] = None


class PluginRequestDto(Base):
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    params: Optional[str] = ""
    q: Optional[PluginQuestionDto] = None


class PluginAnswerDto(Base):
    ergebnis: Optional[CalcErgebnisDto] = None
    answerText: Optional[str] = ""
    ze: Optional[str] = ""


class PluginScoreInfoDto(Base):
    schuelerErgebnis: Optional[CalcErgebnisDto] = None
    zielEinheit: Optional[str] = ""
    punkteIst: float = 0.0
    punkteSoll: float = 0.0
    status: Optional[str] = "FALSCH"
    htmlScoreInfo: Optional[str] = ""
    feedback: Optional[str] = ""


class PluginDto(Base):
    imageUrl: Optional[str] = ""
    pig: bool = True
    result: bool = True
    tagName: Optional[str] = "plugintag"
    width: int = 500
    height: int = 500
    params: Optional[Dict[str, str]] = Field(default_factory=dict)
    jsonData: Optional[str] = None


class LoadPluginRequestDto(Base):
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    params: Optional[str] = ""
    q: Optional[PluginQuestionDto] = None
    nr: int = 0
    configurationID: Optional[str] = None


class PluginRenderLatexRequestDto(Base):
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    pluginDto: Optional[PluginDto] = None
    answer: Optional[str] = ""
    mode: Optional[str] = "default"


class PluginRenderResultRequestDto(Base):
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    tex: bool = False
    pluginDto: Optional[PluginDto] = None
    antwort: Optional[str] = ""
    toleranz: Optional[ToleranzDto] = None
    varsQuestion: Optional[VarHashDto] = None
    answerDto: Optional[PluginAnswerDto] = None
    grade: float = 1.0


class PluginRenderDto(Base):
    source: Optional[str] = ""
    images: Optional[Dict[str, str]] = Field(default_factory=dict)


class PluginScoreRequestDto(Base):
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    pluginDto: Optional[PluginDto] = None
    antwort: Optional[str] = ""
    toleranz: Optional[ToleranzDto] = None
    varsQuestion: Optional[VarHashDto] = None
    answerDto: Optional[PluginAnswerDto] = None
    grade: float = 1.0


class PluginAngabeRequestDto(Base):
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    text: Optional[str] = ""
    q: Optional[PluginQuestionDto] = None


class PluginUpdateJavascriptRequestDto(Base):
    typ: Optional[str] = ""
    name: Optional[str] = ""
    config: Optional[str] = ""
    pluginDef: Optional[str] = ""
    jsResult: Optional[str] = ""


class PluginDatasetDto(Base):
    name: Optional[str] = ""
    bereich: Optional[str] = ""
    einheit: Optional[str] = ""
    useTemplate: bool = False


class PluginDatasetListDto(Base):
    datasets: Optional[List[PluginDatasetDto]] = Field(default_factory=list)


class ConfigurationMode(IntEnum):
    STRING = 0
    JSF = 1
    JAVASCRIPT = 2
    URL = 3


class PluginConfigurationInfoRequestDto(Base):
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    configurationID: Optional[str] = None
    timeout: int = 300


class PluginConfigurationInfoDto(Base):
    configurationID: Optional[str] = ""
    configurationMode: ConfigurationMode = ConfigurationMode.STRING
    useQuestion: bool = True
    useVars: bool = True
    useCVars: bool = True
    useMaximaVars: bool = True
    useMVars: bool = True
    addDataSet: bool = False
    calcMaxima: bool = False
    externUrl: bool = False
    javaScriptMethode: Optional[str] = None
    configurationUrl: Optional[str] = ""


class PluginConfigurationRequestDto(Base):
    typ: Optional[str] = ""
    configurationID: Optional[str] = ""


class PluginConfigDto(Base):
    typ: Optional[str] = ""
    name: Optional[str] = ""
    config: Optional[str] = ""
    tagName: Optional[str] = "plugintag"
    width: int = 500
    height: int = 500
    configurationID: Optional[str] = ""
    errorMsg: Optional[str] = None
    pluginDto: Optional[PluginDto] = None
    pluginDtoUri: Optional[str] = ""
    pluginDtoToken: Optional[str] = ""
    params: Optional[Dict[str, Any]] = Field(default_factory=dict)
    jsonData: Optional[str] = None


class PluginSetConfigurationDataRequestDto(Base):
    typ: Optional[str] = ""
    configurationID: Optional[str] = None
    configuration: Optional[str] = ""
    questionDto: Optional[PluginQuestionDto] = None


class AdminInfoDto(Base):
    applicationname: Optional[str] = ""
    pid: int = 0
    applicationhome: Optional[str] = ""
    startupDate: int = 0
    uptime: int = 0
    version: Optional[str] = "python"
    servername: Optional[str] = ""
    system: Optional[str] = ""
    encoding: Optional[str] = ""
    javaVersion: Optional[str] = ""
    ip: Optional[str] = ""
    dockerName: Optional[str] = ""
    uriIntern: Optional[str] = ""
    uriInternEnabled: bool = True
    uriExtern: Optional[str] = ""
    uriExternEnabled: bool = True


class ServiceInfoDTO(Base):
    serviceName: Optional[str] = ""
    version: Optional[str] = ""
    author: Optional[str] = "LeTTo"
    license: Optional[str] = ""
    endpoints: Optional[str] = ""
    jarfilename: Optional[str] = ""
    starttime: Optional[str] = ""
    adminInfoDto: Optional[AdminInfoDto] = None
    jarLibs: Optional[List[str]] = Field(default_factory=list)
