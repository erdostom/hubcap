require "minitest/autorun"
load File.expand_path("../bin/signoz_dashboards", __dir__)

class SignozDashboardsTest < Minitest::Test
  ROOT = File.expand_path("../signoz/dashboards", __dir__)
  STAGING = File.join(ROOT, "syk")

  def setup
    @client = SignozDashboards.new(url: "https://example.invalid", api_key: "test")
    @remote = []
    remote = @remote
    @client.define_singleton_method(:request) do |type, &validate|
      raise "Unexpected write" unless type == Net::HTTP::Get
      validate.call(remote)
      remote
    end
  end

  def test_staging_is_separate_from_default_target
    assert_empty @client.plan(ROOT).select { |change| change[:name] == "sykpatientsv2-staging" }
    refute @client.plan(STAGING).any? { |change| change[:name].start_with?("sample-") }
    staging = @client.plan(STAGING).find { |change| change[:name] == "sykpatientsv2-staging" }
    assert_equal "CREATE", staging[:action]
    @remote << {"id" => "10000000-0000-4000-8000-000000000000", "data" => staging[:data]}
    assert_equal "UNCHANGED", @client.plan(STAGING).find { |change| change[:name] == staging[:name] }[:action]
  end

  def test_every_panel_filters_to_staging_requests
    dashboard = JSON.parse(File.read(File.join(STAGING, "sykpatientsv2-staging.json")))
    widgets = dashboard.fetch("widgets")
    assert_equal widgets.map { |w| w.fetch("id") }.sort, dashboard.fetch("layout").map { |x| x.fetch("i") }.sort
    queries = widgets.flat_map { |widget| widget.fetch("query").fetch("builder").fetch("queryData") }
    queries.each do |query|
      filter = query.fetch("filter").fetch("expression")
      assert_includes filter, "service.name = 'sykpatientsv2-staging'"
      assert_includes filter, "kind_string = 'Server'"
      assert_includes filter, "http.route != '/up'"
    end
    expressions = queries.flat_map { |q| q.fetch("aggregations").map { |a| a.fetch("expression") } }
    %w[p90 p95 p99].each { |p| assert_includes expressions, "#{p}(duration_nano)" }
    list = widgets.find { |w| w["panelTypes"] == "list" }
    assert_equal [{"columnName" => "duration_nano", "order" => "desc"}],
      list.dig("query", "builder", "queryData", 0, "orderBy")
    assert_empty list.fetch("selectedTracesFields").map { |field| field["name"] } & %w[url.path url.query http.url]
  end
end
